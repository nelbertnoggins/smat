"""Trusted single-host supervisor. Workers never receive Docker or database access."""

import asyncio
import json
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4

import httpx

from .api import member_api
from .board import TOOLS
from .controller import Fenced
from .gateway import MODEL, OUTPUT_LIMIT, PROMPT_LIMIT

VERSION = "1.0.129"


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
    def __init__(self, repo, revision):
        self.repo, self.revision = repo, revision
        self.image = docker(
            "image", "inspect", "--format", "{{.Id}}", "smat-worker:" + VERSION
        )
        self.name = "copilot:" + VERSION + "@" + self.image
        self.volume = self.cid = self.relay = self.dispatcher = self.pump = None

    async def route(self, client, lease):
        # The stream is bound to this run. Untrusted frames cannot choose an
        # origin, run, HTTP method, operator route or provider credentials.
        while True:
            frame = await receive(self.relay)
            path = frame["path"]
            if path not in ("/tools/post", "/tools/search", "/v1/chat/completions"):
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
        await send(self.relay, tools=TOOLS)
        if (await self.relay.stdout.readline()).strip() != b"ready":
            raise RuntimeError("Worker not ready")
        self.pump = asyncio.create_task(self.route(client, lease))
        await asyncio.to_thread(checkout, self.repo, self.revision, self.cid)
        self.dispatcher = await process(
            "node", str(Path(__file__).with_name("dispatcher.mts")), self.cid, VERSION
        )
        return self.cid, (await receive(self.dispatcher))["sessionId"]

    async def prompt(self, goal):
        await send(self.dispatcher, goal=goal)
        response = asyncio.create_task(receive(self.dispatcher))
        try:
            done, _ = await asyncio.wait(
                [response, self.pump], return_when=asyncio.FIRST_COMPLETED
            )
            if self.pump in done:
                self.pump.result()
            return response.result()["answer"]
        finally:
            response.cancel()
            await asyncio.gather(response, return_exceptions=True)

    async def remove(self):
        if self.pump:
            self.pump.cancel()
            await asyncio.gather(self.pump, return_exceptions=True)
        if self.dispatcher and self.dispatcher.returncode is None:
            self.dispatcher.terminate()
        if self.cid:
            await asyncio.to_thread(docker, "rm", "-f", self.cid)
        for proc in (self.dispatcher, self.relay):
            if proc:
                proc.stdin.close()
                await asyncio.wait_for(proc.wait(), timeout=10)
        if self.volume:
            docker("volume", "rm", self.volume)


class FakeRuntime:
    """Drive the same authenticated ASGI routes without Docker or Copilot."""

    name = "fake"

    async def start(self, lease, client):
        self.client, self.lease = client, lease
        return "fake-" + lease.member, uuid4().hex

    async def call(self, path, body):
        reply = await self.client.post(
            "/runs/" + self.lease.run + path,
            json=body,
            headers={"Authorization": "Bearer " + self.lease.token},
        )
        return reply.raise_for_status().text

    async def prompt(self, goal):
        messages = [{"role": "user", "content": goal}]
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
                return delta["content"]
            tool = delta["tool_calls"][0]["function"]
            result = await self.call(
                "/tools/" + tool["name"].removeprefix("smat-"),
                {"request_id": uuid4().hex, "arguments": json.loads(tool["arguments"])},
            )
            messages.extend([delta, {"role": "tool", "content": result}])

    async def remove(self):
        pass


async def supervise(controller, run, runtime, provider):
    record = controller.export(run)
    if (runtime.name, provider.mode) != (record["runtime"], record["provider"]):
        raise ValueError("Run configuration mismatch")
    try:
        lease = controller.launch(run)
    except Fenced:
        # Never acknowledge cleanup for a different supervisor's lease.
        if (
            not controller.running(run)
            and not controller.export(run)["members"][0]["lease_epoch"]
        ):
            controller.stop(run, "deadline")
            controller.stopped(run)
            return controller.export(run)
        raise
    transport = httpx.ASGITransport(app=member_api(controller, provider))
    async with httpx.AsyncClient(
        transport=transport, base_url="http://smat", trust_env=False
    ) as client:

        async def work():
            cid, sid = await runtime.start(lease, client)
            controller.ready(lease, cid, sid)
            return await runtime.prompt(record["goal"])

        task = asyncio.create_task(work())
        try:
            while controller.running(run):
                done, _ = await asyncio.wait([task], timeout=0.25)
                if done:
                    if not controller.running(run):
                        break
                    controller.stop(run, "turn_complete", task.result())
                    break
        finally:
            try:
                controller.stop(run, "worker_failed")
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
                await runtime.remove()
            controller.stopped(run)
    return controller.export(run)
