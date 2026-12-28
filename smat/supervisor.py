"""Trusted single-host supervisor. Workers never receive Docker or database access."""

import asyncio
import json
import os
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4

import httpx

from .api import member_api
from .controller import Fenced
from .gateway import MODEL, OUTPUT_LIMIT, PROMPT_LIMIT
from .tools import CONTRACTS, MUTATIONS, TOOLS

VERSION = "1.0.129"
ROUTES = {"/v1/chat/completions"} | {"/tools/" + name for name in CONTRACTS}


def docker(*args):
    return subprocess.check_output(["docker", *args], timeout=45, text=True).strip()


def checkout(repo, revision, cid):
    # Transfer a shallow bare remote, never a host checkout, .git/config or hooks.
    with tempfile.TemporaryDirectory() as tmp:
        remote = Path(tmp) / "shared.git"
        subprocess.run(
            [
                "git",
                "clone",
                "-q",
                "--bare",
                "--no-tags",
                "--depth=1",
                repo.as_uri(),
                str(remote),
            ],
            check=True,
            timeout=45,
        )
        subprocess.run(
            ["git", "-C", remote, "config", "--remove-section", "remote.origin"],
            check=True,
        )
        with tempfile.TemporaryFile() as archive:
            subprocess.run(
                ["tar", "-C", tmp, "-cf", "-", "shared.git"], stdout=archive, check=True
            )
            archive.seek(0)
            subprocess.run(
                ["docker", "exec", "-i", cid, "tar", "-C", "/member", "-xf", "-"],
                stdin=archive,
                check=True,
                timeout=45,
            )
    docker(
        "exec", cid, "git", "clone", "-q", "file:///member/shared.git", "/member/work"
    )
    if docker("exec", cid, "git", "rev-parse", "HEAD") != revision:
        raise RuntimeError("Repository HEAD changed during launch")


async def process(*args):
    return await asyncio.create_subprocess_exec(
        *args,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        limit=2**20,
    )


async def send(proc, **data):
    proc.stdin.write((json.dumps(data) + "\n").encode())
    await proc.stdin.drain()


async def receive(proc):
    line = await proc.stdout.readline()
    if not line:
        raise RuntimeError("Worker transport closed")
    return json.loads(line)


class DockerRuntime:
    def __init__(self, repo, revision, *, image=None):
        self.repo, self.revision = repo, revision
        self.image = image or docker(
            "image", "inspect", "--format", "{{.Id}}", "smat-worker:" + VERSION
        )
        self.name = "copilot:" + VERSION + "@" + self.image
        self.volume = self.cid = self.relay = self.dispatcher = self.pump = None

    def peer(self):
        # Use the same pinned image even if the tag changes after creation.
        return DockerRuntime(self.repo, self.revision, image=self.image)

    async def route(self, client, lease):
        # The stream is bound to this run. Untrusted frames cannot choose an
        # origin, run, HTTP method, operator route or provider credentials.
        while True:
            frame = await receive(self.relay)
            path = frame["path"]
            if path not in ROUTES:
                raise RuntimeError("Unexpected worker route")
            response = await client.post(
                "/runs/" + lease.run + path,
                json=frame["body"],
                headers={"Authorization": "Bearer " + lease.token},
            )
            await send(self.relay, status=response.status_code, body=response.text)

    async def start(self, lease, client):
        labels = [
            "--label",
            "smat.run=" + lease.run,
            "--label",
            "smat.member=" + lease.member,
            "--label",
            "smat.epoch=" + str(lease.epoch),
        ]
        self.volume = docker("volume", "create", *labels)
        self.cid = docker(
            "create",
            *labels,
            "--env",
            f"COPILOT_MODEL={MODEL}",
            "--env",
            f"COPILOT_PROVIDER_MAX_PROMPT_TOKENS={PROMPT_LIMIT}",
            "--env",
            f"COPILOT_PROVIDER_MAX_OUTPUT_TOKENS={OUTPUT_LIMIT}",
            "--network=none",
            "--log-driver=none",
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--memory=1g",
            "--pids-limit=128",
            "--cpus=1",
            "--tmpfs=/tmp:rw,size=128m",
            "--user=10001:10001",
            "-v",
            self.volume + ":/member",
            "-i",
            self.image,
        )
        self.relay = await process("docker", "start", "-ai", self.cid)
        await send(self.relay, tools=TOOLS, mutations=sorted(MUTATIONS))
        if (await self.relay.stdout.readline()).strip() != b"ready":
            raise RuntimeError("Worker not ready")
        self.pump = asyncio.create_task(self.route(client, lease))
        await asyncio.to_thread(checkout, self.repo, self.revision, self.cid)
        root = Path(
            os.getenv("SMAT_RECEIPTS_DIR", Path.home() / ".local/state/smat/receipts")
        )
        self.dispatcher = await process(
            "node",
            str(Path(__file__).with_name("dispatcher.mts").resolve()),
            self.cid,
            VERSION,
            str(root / lease.run / lease.member),
        )
        return self.cid, (await receive(self.dispatcher))["sessionId"]

    async def deliver(self, delivery):
        await send(
            self.dispatcher,
            text=delivery.text,
            batchId=delivery.batch_id,
            seq=delivery.seq,
        )
        response = asyncio.create_task(receive(self.dispatcher))
        try:
            done, _ = await asyncio.wait(
                [response, self.pump], return_when=asyncio.FIRST_COMPLETED
            )
            if self.pump in done:
                self.pump.result()
            result = response.result()
            if result["batchId"] != delivery.batch_id:
                raise RuntimeError("Incorrect completion receipt")
            return result["answer"]
        finally:
            response.cancel()
            await asyncio.gather(response, return_exceptions=True)

    async def forget(self, delivery):
        await send(self.dispatcher, acknowledged=True, batchId=delivery.batch_id)
        if (await receive(self.dispatcher))["forgotten"] != delivery.batch_id:
            raise RuntimeError("Incorrect acknowledgement")

    async def archive(self, lease):
        # Stop all writers before snapshotting. Never unpack worker-controlled
        # paths on the host or copy the private session and request journal.
        if self.dispatcher and self.dispatcher.returncode is None:
            self.dispatcher.terminate()
        await asyncio.to_thread(docker, "stop", "-t", "2", self.cid)
        await asyncio.to_thread(self._snapshot, lease)

    def _snapshot(self, lease):
        root = Path(
            os.getenv("SMAT_ARCHIVES_DIR", Path.home() / ".local/state/smat/archives")
        )
        directory = root / lease.run
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        target = directory / f"{lease.member}.tar"
        with (
            tempfile.TemporaryDirectory(dir=directory) as tmp,
            tempfile.NamedTemporaryFile(dir=tmp, delete=False) as out,
        ):
            subprocess.run(
                ["docker", "cp", self.cid + ":/member/work", "-"],
                stdout=out,
                timeout=45,
                check=True,
            )
            os.fsync(out.fileno())
            out.close()
            os.replace(out.name, target)
            fd = os.open(directory, os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)

    async def remove(self):
        if self.pump:
            self.pump.cancel()
            await asyncio.gather(self.pump, return_exceptions=True)
        if self.dispatcher and self.dispatcher.returncode is None:
            self.dispatcher.terminate()
        if self.cid:
            await asyncio.to_thread(docker, "rm", "-f", self.cid)
            self.cid = None
        for proc in (self.dispatcher, self.relay):
            if proc:
                proc.stdin.close()
                await asyncio.wait_for(proc.wait(), timeout=10)
        if self.volume:
            await asyncio.to_thread(docker, "volume", "rm", self.volume)
            self.volume = None


class FakeRuntime:
    """Drive the same authenticated ASGI routes without Docker or Copilot."""

    name = "fake"

    def peer(self):
        return type(self)()

    async def deliver(self, delivery):
        return await self.prompt(delivery.text)

    async def forget(self, delivery):
        pass

    async def start(self, lease, client):
        self.client, self.lease = client, lease
        self.messages = []
        return "fake-" + lease.member, uuid4().hex

    async def call(self, path, body):
        reply = await self.client.post(
            "/runs/" + self.lease.run + path,
            json=body,
            headers={"Authorization": "Bearer " + self.lease.token},
        )
        return reply.raise_for_status().text

    async def prompt(self, goal):
        messages = self.messages
        messages.append({"role": "user", "content": goal})
        while True:
            stream = await self.call(
                "/v1/chat/completions",
                {
                    "model": MODEL,
                    "messages": messages,
                    "stream": True,
                    "max_tokens": OUTPUT_LIMIT,
                    "tools": [
                        {"type": "function", "function": {"name": "smat-" + t["name"]}}
                        for t in TOOLS
                    ],
                },
            )
            delta = json.loads(stream.splitlines()[0].removeprefix("data: "))[
                "choices"
            ][0]["delta"]
            if "content" in delta:
                messages.append(delta)
                return delta["content"]
            tool = delta["tool_calls"][0]["function"]
            result = await self.call(
                "/tools/" + tool["name"].removeprefix("smat-"),
                {"request_id": uuid4().hex, "arguments": json.loads(tool["arguments"])},
            )
            if tool["name"] == "smat-retire" and "result" in json.loads(result):
                return None
            messages.extend([delta, {"role": "tool", "content": result}])

    async def archive(self, lease):
        pass

    async def remove(self):
        pass


async def supervise(controller, run, runtime, provider):
    record = controller.export(run)
    if (runtime.name, provider.mode) != (record["runtime"], record["provider"]):
        raise ValueError("Run configuration mismatch")
    try:
        first = controller.launch(run, first=True)
    except Fenced:
        # Never acknowledge cleanup for a different supervisor's lease.
        if not controller.running(run) and not any(
            m["lease_epoch"] for m in controller.export(run)["members"]
        ):
            controller.stop(run, "deadline")
            controller.stopped(run)
            return controller.export(run)
        raise
    transport = httpx.ASGITransport(app=member_api(controller, provider))
    async with httpx.AsyncClient(
        transport=transport, base_url="http://smat", trust_env=False
    ) as client:
        workers = {}
        tasks = {}
        answer = None

        async def provision(lease, worker):
            try:
                cid, sid = await worker.start(lease, client)
            except (
                OSError,
                RuntimeError,
                subprocess.SubprocessError,
                ValueError,
                KeyError,
            ):
                # Never release a permit before removal, or cascade to a recruiter.
                await worker.remove()
                del workers[lease]
                controller.launch_failed(lease)
                return
            controller.ready(lease, cid, sid)

        async def deliver(lease, worker, delivery):
            nonlocal answer
            result = await worker.deliver(delivery)
            controller.acknowledge(lease, delivery)
            if lease == first and delivery.kind == "kickoff":
                # Preserve the single-worker export. Never export private DM turns.
                answer = result
            await worker.forget(delivery)

        def start(lease, worker):
            workers[lease] = worker
            tasks[lease] = asyncio.create_task(provision(lease, worker))

        cleaning = {}

        async def retire(lease, worker, turn):
            if turn:
                turn.cancel()
                # The revoked transport may already have failed or returned an
                # answer. The retirement transaction is the turn receipt.
                await asyncio.gather(turn, return_exceptions=True)
            for action in (lambda: worker.archive(lease), worker.remove):
                for attempt in range(3):
                    try:
                        await action()
                        break
                    except (OSError, RuntimeError, subprocess.SubprocessError):
                        if attempt == 2:
                            raise
                        await asyncio.sleep(0.1 * 2**attempt)
            controller.retired(lease)

        def collect_retirements():
            pending = controller.retiring(run)
            for lease in list(workers):
                if (lease.member, lease.epoch) in pending:
                    cleaning[lease] = asyncio.create_task(
                        retire(lease, workers.pop(lease), tasks.pop(lease, None))
                    )

        start(first, runtime)
        try:
            while controller.running(run):
                collect_retirements()
                for lease, task in list(tasks.items()):
                    if task.done():
                        task.result()
                        del tasks[lease]
                while lease := controller.launch(run, optional=True):
                    start(lease, runtime.peer())
                # At most one provisioning or turn task per identity. Keep idle
                # sessions alive while any other peer can still send work.
                for lease, worker in workers.items():
                    if lease not in tasks and (delivery := controller.claim(lease)):
                        tasks[lease] = asyncio.create_task(
                            deliver(lease, worker, delivery)
                        )
                pending = list(tasks.values()) + [
                    t for t in cleaning.values() if not t.done()
                ]
                if pending:
                    await asyncio.wait(
                        pending, timeout=0.1, return_when=asyncio.FIRST_COMPLETED
                    )
                else:
                    for task in cleaning.values():
                        task.result()
                    if not workers and not cleaning:
                        controller.stop(run, "worker_failed")
                        break
                    if controller.finish_if_idle(run, answer):
                        break
        except Fenced:
            if controller.running(run):
                raise
        finally:
            try:
                controller.stop(run, "worker_failed")
                # Stop and retire share the run lock: collect any retire that
                # committed just before the run-wide fence. Never cancel cleanup.
                collect_retirements()
            finally:
                for task in tasks.values():
                    task.cancel()
                await asyncio.gather(*tasks.values(), return_exceptions=True)
                results = await asyncio.gather(
                    *cleaning.values(),
                    *(w.remove() for w in workers.values()),
                    return_exceptions=True,
                )
                for result in results:
                    if isinstance(result, BaseException):
                        raise result
            controller.stopped(run)
    return controller.export(run)
