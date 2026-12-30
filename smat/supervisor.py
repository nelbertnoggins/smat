"""Trusted single-host supervisor. Workers never receive Docker or database access."""

import asyncio
import json
import os
import subprocess
import tempfile
from functools import partial
from pathlib import Path
from uuid import UUID, uuid4

import httpx

from .api import member_api
from .controller import Fenced, Launch
from .db import transaction
from .direct import VERSION, is_process
from .evaluation.grading import examples
from .gateway import MODEL, OUTPUT_LIMIT, PROMPT_LIMIT
from .tools import EVAL_TOOLS, MUTATIONS, TOOLS

ROUTES = {"/v1/chat/completions"} | {"/tools/" + tool["name"] for tool in EVAL_TOOLS}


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


def volume_name(lease):
    return f"smat-{lease.run}-{lease.member}"


def resources(lease, kind):
    args = (
        ("ps", "-aq", "--no-trunc") if kind == "container" else ("volume", "ls", "-q")
    )
    return docker(
        *args,
        "--filter",
        "label=smat.run=" + lease.run,
        "--filter",
        "label=smat.member=" + lease.member,
    ).splitlines()


class ACPRuntime:
    """Shared serialized dispatcher protocol; launch and teardown are adapter-specific."""

    pump = None
    confirmed = ()

    async def connect(self, lease, target, root, *, prefix=(), **options):
        spawn = asyncio.create_task(
            asyncio.create_subprocess_exec(
                *prefix,
                "node",
                str(Path(__file__).with_name("dispatcher.mts").resolve()),
                target,
                VERSION,
                str(root / lease.run / lease.member),
                *(
                    [lease.checkpoint.session_id, lease.checkpoint.wait_id or ""]
                    if lease.checkpoint
                    else []
                ),
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                limit=2**20,
                **options,
            )
        )
        # Cancelling create_subprocess_exec can kill just the guardian, after
        # it started children. Publish the handle to drain() before unwinding.
        try:
            self.dispatcher = await asyncio.shield(spawn)
        except asyncio.CancelledError:
            self.dispatcher = await spawn
            raise
        self.session_id = (await receive(self.dispatcher))["sessionId"]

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
                [response, self.pump] if self.pump else [response],
                return_when=asyncio.FIRST_COMPLETED,
            )
            if self.pump in done:
                self.pump.result()
            result = response.result()
            if result["batchId"] != delivery.batch_id:
                raise RuntimeError("Incorrect completion receipt")
            self.confirmed = result.get("notices", ())
            if "suspended" in result:
                self.boundary = result["suspended"]
                return None
            return result["answer"]
        finally:
            response.cancel()
            await asyncio.gather(response, return_exceptions=True)

    async def forget(self, delivery):
        await send(self.dispatcher, acknowledged=True, batchId=delivery.batch_id)
        if (await receive(self.dispatcher))["forgotten"] != delivery.batch_id:
            raise RuntimeError("Incorrect acknowledgement")


class DockerRuntime(ACPRuntime):
    tools = TOOLS

    def __init__(self, repo, revision, *, image=None):
        self.repo, self.revision = repo, revision
        self.image = image or docker(
            "image", "inspect", "--format", "{{.Id}}", "smat-worker:" + VERSION
        )
        self.name = "copilot:" + VERSION + "@" + self.image
        self.volume = self.cid = self.relay = self.dispatcher = self.pump = None

    def peer(self):
        # Use the same pinned image even if the tag changes after creation.
        peer = DockerRuntime(self.repo, self.revision, image=self.image)
        peer.tools = self.tools
        return peer

    async def route(self, client, lease):
        # The stream is bound to this run. Untrusted frames cannot choose an
        # origin, run, HTTP method, operator route or provider credentials.
        journal_ready = False
        while True:
            frame = await receive(self.relay)
            path = frame["path"]
            if path not in ROUTES:
                raise RuntimeError("Unexpected worker route")
            if path == "/tools/recruit" and not journal_ready:
                script = Path(__file__).with_name("recruit_checkpoint.py").read_text()
                await asyncio.to_thread(
                    docker,
                    "exec",
                    self.cid,
                    "python",
                    "-I",
                    "-c",
                    script,
                    self.session_id,
                )
                journal_ready = True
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
        if lease.checkpoint:
            if resources(lease, "volume") != [volume_name(lease)] or resources(
                lease, "container"
            ):
                raise RuntimeError("Missing or ambiguous checkpoint")
            self.volume = volume_name(lease)
        else:
            if resources(lease, "container") or resources(lease, "volume"):
                raise RuntimeError("Unreconciled worker resources")
            volume = docker("volume", "create", *labels, volume_name(lease))
            if resources(lease, "volume") != [volume]:
                raise RuntimeError("Ambiguous member volume")
            self.volume = volume
        self.cid = docker(
            "create",
            "--name",
            volume_name(lease),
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
        await send(self.relay, tools=self.tools, mutations=sorted(MUTATIONS))
        if (await self.relay.stdout.readline()).strip() != b"ready":
            raise RuntimeError("Worker not ready")
        if not lease.checkpoint:
            await asyncio.to_thread(checkout, self.repo, self.revision, self.cid)
        root = Path(
            os.getenv("SMAT_RECEIPTS_DIR", Path.home() / ".local/state/smat/receipts")
        )
        await self.connect(lease, self.cid, root)
        self.pump = asyncio.create_task(self.route(client, lease))
        return self.cid, self.session_id

    def verify(self, lease, checkpoint):
        if resources(lease, "volume") != [volume_name(lease)] or resources(
            lease, "container"
        ):
            raise RuntimeError("Missing or ambiguous checkpoint")
        script = Path(__file__).with_name("checkpoint.py").read_text()
        docker(
            "run",
            "--rm",
            "--network=none",
            "--cap-drop=ALL",
            "--read-only",
            "--security-opt=no-new-privileges",
            "--memory=128m",
            "--pids-limit=16",
            "--user=10001:10001",
            "-v",
            volume_name(lease) + ":/member:ro",
            "--entrypoint",
            "python",
            self.image,
            "-I",
            "-c",
            script,
            checkpoint.session_id,
            checkpoint.wait_id,
        )

    async def save(self, lease, checkpoint, *, recover=False):
        if recover:
            # Old lease already fenced in the wait transaction. Stop its
            # writer before verifying durable evidence, even after lost rm ack.
            for cid in await asyncio.to_thread(resources, lease, "container"):
                await asyncio.to_thread(docker, "rm", "-f", cid)
        else:
            if getattr(self, "boundary", None) != checkpoint.wait_id:
                raise RuntimeError("Missing cancellation boundary")
            await self.detach()
        for attempt in range(3):
            try:
                await asyncio.to_thread(self.verify, lease, checkpoint)
                return
            except (OSError, subprocess.SubprocessError):
                if attempt == 2:
                    raise
                await asyncio.sleep(0.1 * 2**attempt)

    async def discard(self, lease):
        if volume_name(lease) in await asyncio.to_thread(resources, lease, "volume"):
            await asyncio.to_thread(docker, "volume", "rm", volume_name(lease))

    async def reconcile(self, lease, state, has_session):
        # The original stdio channels die with their host. Never start a new
        # writer until every old container for this identity is gone.
        for cid in await asyncio.to_thread(resources, lease, "container"):
            await asyncio.to_thread(docker, "rm", "-f", cid)
        if state not in ("stopping", "retiring", "provisioning"):
            return
        if volume_name(lease) in await asyncio.to_thread(resources, lease, "volume"):
            if has_session:
                await asyncio.to_thread(self._snapshot, lease)
            await self.discard(lease)
        elif has_session and not self.archive_path(lease).is_file():
            raise RuntimeError("Missing workspace and archive")

    async def archive(self, lease):
        # Stop all writers before snapshotting. Never unpack worker-controlled
        # paths on the host or copy the private session and request journal.
        if self.dispatcher and self.dispatcher.returncode is None:
            self.dispatcher.terminate()
        await asyncio.to_thread(docker, "stop", "-t", "2", self.cid)
        await asyncio.to_thread(self._snapshot, lease)

    def archive_path(self, lease):
        root = Path(
            os.getenv("SMAT_ARCHIVES_DIR", Path.home() / ".local/state/smat/archives")
        )
        directory = root / lease.run
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        return directory / f"{lease.member}.tar"

    def _snapshot(self, lease):
        target = self.archive_path(lease)
        directory = target.parent
        with (
            tempfile.TemporaryDirectory(dir=directory) as tmp,
            tempfile.NamedTemporaryFile(dir=tmp, delete=False) as out,
        ):
            subprocess.run(
                [
                    "docker",
                    "run",
                    "--rm",
                    "--network=none",
                    "--read-only",
                    "--cap-drop=ALL",
                    "--security-opt=no-new-privileges",
                    "--memory=128m",
                    "--pids-limit=16",
                    "--user=10001:10001",
                    "--mount",
                    f"type=volume,src={volume_name(lease)},dst=/member,readonly",
                    "--entrypoint",
                    "tar",
                    self.image,
                    "-C",
                    "/member",
                    "-cf",
                    "-",
                    "work",
                ],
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

    async def detach(self):
        # Drop compute but keep the volume for the same logical member.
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

    async def remove(self):
        volume = self.volume
        await self.detach()
        if volume:
            await asyncio.to_thread(docker, "volume", "rm", volume)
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
        if lease.checkpoint:
            if lease.checkpoint.fake_history is None:
                raise RuntimeError("Missing fake checkpoint")
            self.messages = json.loads(lease.checkpoint.fake_history)
            if lease.checkpoint.wait_id and (
                json.loads(self.messages[-1]["content"])["result"]["wait_id"]
                != lease.checkpoint.wait_id
            ):
                raise RuntimeError("Missing wait evidence")
            return f"fake-{lease.member}-{lease.epoch}", lease.checkpoint.session_id
        self.messages = []
        return "fake-" + lease.member, uuid4().hex

    async def save(self, lease, checkpoint, *, recover=False):
        if recover:
            raise RuntimeError("Cannot recover uncommitted fake memory")
        await self.detach()
        return json.dumps(self.messages)

    async def detach(self):
        await self.remove()

    async def reconcile(self, lease, state, has_session):
        pass

    async def discard(self, lease):
        pass

    def persist(self):
        if hasattr(self, "controller"):
            self.controller.snapshot_fake(self.lease, self.messages)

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
        self.persist()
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
                self.persist()
                return delta["content"]
            tool = delta["tool_calls"][0]["function"]
            result = await self.call(
                "/tools/" + tool["name"].removeprefix("smat-"),
                {"request_id": uuid4().hex, "arguments": json.loads(tool["arguments"])},
            )
            messages.extend([delta, {"role": "tool", "content": result}])
            self.persist()
            if tool["name"] in ("smat-retire", "smat-wait") and "result" in json.loads(
                result
            ):
                return None

    async def archive(self, lease):
        pass

    async def remove(self):
        pass


async def supervise(
    controller, run, runtime, provider, *, recover=False, shutdown=None
):
    # Connection-scoped mutex: a second foreground process must not clean up
    # the first one's resources. There is no open row transaction during I/O.
    try:
        run = UUID(run).hex
    except ValueError:
        raise Fenced() from None
    with transaction() as cur:
        cur.execute("SELECT GET_LOCK(%s,0) AS owned", ("smat.run." + run,))
        if not cur.fetchone()["owned"]:
            raise Fenced()
        return await _supervise(controller, run, runtime, provider, recover, shutdown)


async def _supervise(controller, run, runtime, provider, recover, shutdown):
    record = controller.export(run)
    if (runtime.name, provider.mode) != (record["runtime"], record["provider"]):
        raise ValueError("Run configuration mismatch")
    if record["state"] == "stopped" or (
        not recover and any(m["lease_epoch"] for m in record["members"])
    ):
        raise Fenced()
    direct = is_process(runtime.name)
    if direct and (
        runtime.profile.model != record["model"]
        or runtime.revision != record["revision"]
    ):
        raise ValueError("Run configuration mismatch")
    if direct:
        await asyncio.to_thread(runtime.bind, controller, record)
    primary = record["members"][0]["member_id"]
    check_examples = None
    if record["evaluation"]:
        runtime.tools = EVAL_TOOLS
        check_examples = partial(examples, runtime.image)
    transport = httpx.ASGITransport(
        app=member_api(controller, provider, check_examples=check_examples)
    )
    async with httpx.AsyncClient(
        transport=transport, base_url="http://smat", trust_env=False
    ) as client:
        workers = {}
        tasks = {}
        answer = None

        async def provision(lease, worker):
            for attempt in range(3):
                if not controller.running(run):
                    return
                try:
                    if isinstance(worker, FakeRuntime):
                        worker.controller = controller
                    if lease.checkpoint:
                        cid, sid = await asyncio.wait_for(
                            worker.start(lease, client), 15
                        )
                        if sid != lease.checkpoint.session_id:
                            raise RuntimeError("Wrong restored session")
                    else:
                        cid, sid = await worker.start(lease, client)
                except (
                    OSError,
                    RuntimeError,
                    subprocess.SubprocessError,
                    ValueError,
                    KeyError,
                    IndexError,
                    TypeError,
                ):
                    if not lease.checkpoint:
                        # Never release a permit before removal, or cascade to a recruiter.
                        await worker.remove()
                        del workers[lease]
                        controller.launch_failed(lease)
                        return
                    # Keep one reserved, inactive lease throughout recovery. No
                    # new process until the previous writer has been removed.
                    await worker.detach()
                    if attempt == 2:
                        del workers[lease]
                        controller.checkpoint_failed(lease, lease.checkpoint.wait_id)
                        return
                    controller.retry(lease, "reload")
                    await asyncio.sleep(0.1 * 2**attempt)
                    if not controller.running(run):
                        return
                    workers[lease] = worker = runtime.peer()
                else:
                    if isinstance(worker, FakeRuntime):
                        worker.persist()
                    controller.ready(lease, cid, sid)
                    return

        async def deliver(lease, worker, delivery):
            nonlocal answer
            if not controller.running(run):
                return
            result = await worker.deliver(delivery)
            if result is None and (lease.member, lease.epoch) in controller.suspending(
                run
            ):
                return
            if direct:
                controller.acknowledge(
                    lease, delivery, visible=result, confirmed=worker.confirmed
                )
            else:
                controller.acknowledge(lease, delivery)
            if lease.member == primary and delivery.kind == "kickoff":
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
                        controller.retry(lease, "retire")
                        await asyncio.sleep(0.1 * 2**attempt)
            controller.retired(lease)

        def collect_retirements():
            pending = controller.retiring(run)
            for lease in list(workers):
                if (lease.member, lease.epoch) in pending:
                    cleaning[lease] = asyncio.create_task(
                        retire(lease, workers.pop(lease), tasks.pop(lease, None))
                    )

        async def suspend(lease, worker, checkpoint, turn=None, *, restart=False):
            try:
                if turn:
                    # Wait for ACP's cancelled reply, not merely the DB fence.
                    await asyncio.wait_for(turn, 10)
                history = await worker.save(lease, checkpoint, recover=restart)
            except (
                OSError,
                RuntimeError,
                subprocess.SubprocessError,
                ValueError,
                KeyError,
                Fenced,
            ):
                await worker.detach()
                controller.checkpoint_failed(lease, checkpoint.wait_id)
                return
            controller.suspended(
                lease,
                checkpoint.wait_id,
                history,
                confirmed=worker.confirmed if direct and not restart else (),
            )

        def collect_suspensions():
            pending = controller.suspending(run)
            for lease in list(workers):
                if checkpoint := pending.get((lease.member, lease.epoch)):
                    cleaning[lease] = asyncio.create_task(
                        suspend(
                            lease,
                            workers.pop(lease),
                            checkpoint,
                            tasks.pop(lease, None),
                        )
                    )

        async def drain(*, pause=False):
            # The database fence precedes cancellation. Wait and retire have
            # their own durable boundaries; never cancel their cleanup tasks.
            collect_retirements()
            if pause:
                collect_suspensions()
            for task in tasks.values():
                task.cancel()
            await asyncio.gather(*tasks.values(), return_exceptions=True)
            results = await asyncio.gather(
                *cleaning.values(),
                *(w.detach() for w in workers.values()),
                return_exceptions=True,
            )
            for result in results:
                if isinstance(result, BaseException):
                    raise result
            tasks.clear()
            cleaning.clear()
            workers.clear()

        async def reconcile():
            snapshot = controller.export(run)
            pending = controller.suspending(run)
            for m in snapshot["members"]:
                state = m["state"]
                if state in ("failed", "retired", "stopped") or not m["lease_epoch"]:
                    continue
                lease = Launch(run, m["member_id"], m["lease_epoch"], "")
                if state == "suspending":
                    checkpoint = pending.get((lease.member, lease.epoch))
                    if checkpoint:
                        await suspend(lease, runtime.peer(), checkpoint, restart=True)
                    continue
                await runtime.reconcile(lease, state, bool(m["session_id"]))
                if state == "retiring":
                    controller.retired(lease)

        async def tick():
            collect_retirements()
            collect_suspensions()
            for lease, task in list(tasks.items()):
                if task.done():
                    task.result()
                    del tasks[lease]
            while lease := controller.launch(run, optional=True):
                first = lease.epoch == 1 and lease.member == primary
                start(lease, runtime if first else runtime.peer())
            # At most one provisioning or turn task per identity. On a takeover,
            # retry the original batch; the dispatcher checks its receipt first.
            for lease, worker in workers.items():
                if lease not in tasks and (
                    delivery := controller.claim(lease, recover=True)
                ):
                    tasks[lease] = asyncio.create_task(deliver(lease, worker, delivery))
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
                    members = controller.export(run)["members"]
                    if all(m["state"] == "failed" for m in members):
                        controller.stop(run, "worker_failed")
                        return
                if not controller.finish_if_idle(run, answer):
                    await asyncio.sleep(0.05)

        paused_exit = False
        try:
            if recover:
                controller.interrupt(run)
                await reconcile()
            while True:
                state = controller.poll(run)
                if shutdown and shutdown.is_set() and state == "running":
                    controller.pause(run)
                    continue
                if state == "pausing":
                    controller.interrupt(run)
                    await drain(pause=True)
                    await reconcile()
                    controller.quiesced(run)
                elif state == "paused":
                    if shutdown and shutdown.is_set():
                        paused_exit = True
                        break
                    await asyncio.sleep(0.1)
                elif state == "running":
                    try:
                        await tick()
                    except (Fenced, httpx.HTTPError, RuntimeError):
                        # Pause/stop can race ready, dispatch, or a provider reply.
                        if controller.running(run):
                            raise
                else:
                    break
        finally:
            if not paused_exit:
                controller.stop(run, "worker_failed")
                await drain()
                await reconcile()
                if direct:
                    await asyncio.to_thread(runtime.task.repair, run)
                controller.stopped(run)
    return controller.export(run)
