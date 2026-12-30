"""Trusted-workload adapter for processes inside the SMAT application container."""

import asyncio
import fcntl
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID, uuid4

from . import checkpoint, recruit_checkpoint
from .direct import LOGIN
from .gateway import MAX_BODY, Completion
from .supervisor import ACPRuntime, supervise
from .tools import CONTRACTS, MUTATIONS

HOME = Path("/smat-home")
APP = Path("/opt/smat")
ROOT = HOME / "tasks"


def boundary():
    if (
        Path.home() != HOME
        or os.getuid() != 10001
        or Path(__file__).resolve().parent != APP / "smat"
        or not os.statvfs(APP).f_flag & os.ST_RDONLY
        or Path("/var/run/docker.sock").exists()
        or not {"/smat-home", "/work"}
        <= {
            line.split()[4]
            for line in Path("/proc/self/mountinfo").read_text().splitlines()
        }
    ):
        raise ValueError(
            "Process runtime requires the mounted, read-only SMAT application container"
        )
    if any(
        k.startswith(("COPILOT_", "GH_TOKEN", "GITHUB_", "OPENAI_")) for k in os.environ
    ) or any(
        (HOME / ".copilot" / f).exists() for f in ("providers.json", "mcp-config.json")
    ):
        raise ValueError("Remove inherited account, provider or MCP overrides")


def arguments(channel):
    config = {
        "mcpServers": {
            "smat": {
                "type": "stdio",
                "command": "python",
                "args": ["-I", str(APP / "smat/worker/local.py")],
                "env": {"SMAT_CHANNEL": str(channel)},
                "tools": ["*"],
                "deferTools": "never",
            }
        }
    }
    return [
        "--acp",
        "--stdio",
        "--no-auto-update",
        "--disable-client-telemetry",
        "--sync-session=off",
        "--disable-builtin-mcps",
        "--no-ask-user",
        "--no-custom-instructions",
        "--available-tools",
        *("smat-" + name for name in CONTRACTS),
        "--allow-tool=smat",
        "--additional-mcp-config=" + json.dumps(config),
    ]


class Turn:
    """Bind tool retries to a durable inbox batch, even after a cold restart."""

    def __init__(self, batch):
        self.batch = batch
        self.counts = Counter()

    def request(self, name, args):
        if name not in CONTRACTS or not isinstance(args, dict):
            raise ValueError("Invalid tool")
        if name not in MUTATIONS:
            return uuid4().hex
        key = json.dumps(
            [self.batch, name, args], sort_keys=True, separators=(",", ":")
        )
        self.counts[key] += 1
        return hashlib.sha256(f"{key}:{self.counts[key]}".encode()).hexdigest()[:32]


def workspace(lease):
    return ROOT / lease.run / lease.member


@asynccontextmanager
async def ownership(lease):
    # The guardian inherits this open file description. Even if the supervisor
    # dies, takeover waits until the last writer has actually been reaped.
    root = ROOT / lease.run
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (root / (lease.member + ".lock")).open("a") as lock:
        async with asyncio.timeout(8):
            while True:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    await asyncio.sleep(0.05)
        yield lock.fileno()


class ProcessRuntime(ACPRuntime):
    dispatcher = writer = server = model = turn = None
    session_id = None
    fenced = False
    temporary = None

    def __init__(self, repo, revision, profile, provider):
        boundary()
        if repo.resolve() != Path("/work") or provider.mode != profile.provider:
            raise ValueError("Expected /work and the pinned provider")
        self.repo, self.revision = repo, revision
        self.profile, self.provider = profile, provider
        self.name = profile.name
        self.connections = set()

    def peer(self):
        return type(self)(self.repo, self.revision, self.profile, self.provider)

    async def tool(self, reader, writer):
        self.connections.add(asyncio.current_task())
        try:
            async with asyncio.timeout(15):
                body = json.loads(await reader.readline())
                name, args = body["name"], body["arguments"]
                turn = self.turn
                if not turn or not self.session_id or self.fenced:
                    return
                key = turn.request(name, args)
                if name in MUTATIONS and not await asyncio.to_thread(
                    recruit_checkpoint.synced, self.session_id, HOME
                ):
                    return
                if self.turn is not turn:
                    return
                lease = self.lease
                response = await self.client.post(
                    f"/runs/{lease.run}/tools/{name}",
                    json={"request_id": key, "arguments": args},
                    headers={"Authorization": "Bearer " + lease.token},
                )
                if name in ("wait", "retire") and "result" in response.json():
                    self.fenced = True
                writer.write(response.content + b"\n")
                await writer.drain()
        except (OSError, ValueError, TypeError, KeyError):
            pass
        finally:
            writer.close()
            self.connections.discard(asyncio.current_task())

    async def scripted(self, reader, writer):
        """Loopback fixture only. No credentials, model gateway or member routes."""
        self.connections.add(asyncio.current_task())
        try:
            async with asyncio.timeout(45):
                if await reader.readline() != b"POST /v1/chat/completions HTTP/1.1\r\n":
                    return
                headers = (await reader.readuntil(b"\r\n\r\n")).decode().splitlines()
                sizes = [
                    int(h.split(":", 1)[1])
                    for h in headers
                    if h.lower().startswith("content-length:")
                ]
                if len(sizes) != 1 or not 0 < sizes[0] <= MAX_BODY or not self.turn:
                    return
                data = Completion.model_validate_json(
                    await reader.readexactly(sizes[0])
                ).payload()
                if self.fenced:
                    # The real direct route cannot promise this rejection. Hold
                    # the scripted response briefly while ACP cancellation lands.
                    await asyncio.sleep(0.25)
                    return
                reply = await self.provider.complete(data)
                writer.write(
                    b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\n"
                    + reply
                )
                await writer.drain()
        except (OSError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            pass
        finally:
            writer.close()
            self.connections.discard(asyncio.current_task())

    def checkout(self, cwd, lock):
        # The inherited lock also covers an interrupted initial clone.
        subprocess.run(
            ["git", "clone", "-q", "--no-local", "--depth=1", self.repo, cwd],
            check=True,
            timeout=30,
            pass_fds=(lock,),
            env={"PATH": "/usr/bin:/bin"},
        )
        if (
            subprocess.check_output(
                ["git", "-C", cwd, "rev-parse", "HEAD"],
                text=True,
                env={"PATH": "/usr/bin:/bin"},
            ).strip()
            != self.revision
        ):
            raise RuntimeError("Source revision changed")

    async def start(self, lease, client):
        self.lease, self.client = lease, client
        async with ownership(lease) as lock:
            cwd = workspace(lease)
            if lease.checkpoint:
                if lease.checkpoint.wait_id:
                    self.verify_saved(lease, lease.checkpoint, recover=True)
                if not (cwd / ".git").is_dir():
                    raise RuntimeError("Missing member workspace")
            else:
                # A cancelled thread still runs. Hold the lock descriptor until
                # it has finished, never hand Git a closed or recycled fd.
                clone = asyncio.create_task(asyncio.to_thread(self.checkout, cwd, lock))
                try:
                    await asyncio.shield(clone)
                except asyncio.CancelledError:
                    await clone
                    raise
            self.temporary = tempfile.TemporaryDirectory(prefix="smat-")
            channel = Path(self.temporary.name) / "mcp.sock"
            self.server = await asyncio.start_unix_server(
                self.tool, path=channel, limit=MAX_BODY
            )
            port = None
            if self.profile.provider != LOGIN:
                self.model = await asyncio.start_server(self.scripted, "127.0.0.1", 0)
                port = self.model.sockets[0].getsockname()[1]
            env = {
                "PATH": "/usr/local/bin:/usr/bin:/bin",
                "HOME": str(HOME),
                "SMAT_COPILOT_ARGS": json.dumps(arguments(channel)),
                "SMAT_RATE": self.profile.rate,
                **self.profile.environment(port),
            }
            if self.profile.provider == LOGIN:
                env["GH_CONFIG_DIR"] = self.temporary.name
            reader, self.writer = os.pipe()
            try:
                await self.connect(
                    lease,
                    "process",
                    HOME / "receipts",
                    prefix=(
                        sys.executable,
                        "-I",
                        str(APP / "smat/guardian.py"),
                        str(reader),
                    ),
                    cwd=cwd,
                    env=env,
                    start_new_session=True,
                    pass_fds=(reader, lock),
                )
            finally:
                os.close(reader)
            UUID(self.session_id)
            return "process-" + uuid4().hex, self.session_id

    async def deliver(self, delivery):
        self.turn = Turn(delivery.batch_id)
        try:
            return await super().deliver(delivery)
        finally:
            self.turn = None

    async def detach(self):
        for server in (self.server, self.model):
            if server:
                server.close()
        if self.writer is not None:
            os.close(self.writer)
            self.writer = None
        if self.dispatcher:
            self.dispatcher.stdin.close()
            status = await asyncio.wait_for(self.dispatcher.wait(), 8)
            if status != 0:
                raise RuntimeError("Peer guardian did not confirm descendant cleanup")
        for task in self.connections:
            task.cancel()
        await asyncio.gather(*self.connections, return_exceptions=True)
        if self.temporary:
            self.temporary.cleanup()

    async def reconcile(self, lease, state, has_session):
        async with ownership(lease):
            cwd = workspace(lease)
            if state == "provisioning" and cwd.exists():
                shutil.rmtree(cwd)
            elif has_session and not (cwd / ".git").is_dir():
                raise RuntimeError("Missing member workspace")

    async def save(self, lease, saved, *, recover=False):
        if not recover:
            if getattr(self, "boundary", None) != saved.wait_id:
                raise RuntimeError("Missing cancellation boundary")
            await self.detach()
        async with ownership(lease):
            self.verify_saved(lease, saved, recover=recover)

    @staticmethod
    def verify_saved(lease, saved, *, recover):
        # A committed wait intent (even one visible in events.jsonl) isn't
        # proof that ACP cancelled cleanly and the writer stopped. Only seal
        # the checkpoint after both; a crash before sealing fails closed.
        marker = ROOT / lease.run / f"{lease.member}.{saved.wait_id}.saved"
        if not checkpoint.verify(
            saved.session_id, saved.wait_id, root=HOME, workspace=workspace(lease)
        ):
            raise RuntimeError("Missing wait evidence")
        if recover:
            if not marker.is_file() or marker.read_text() != saved.session_id:
                raise RuntimeError("Unconfirmed wait boundary")
            return
        with marker.open("x") as out:
            out.write(saved.session_id)
            out.flush()
            os.fsync(out.fileno())
        fd = os.open(marker.parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    async def archive(self, lease):
        # Workspaces already live in persistent task storage. Keep in place.
        await self.detach()
        await self.reconcile(lease, "retiring", True)

    async def remove(self):
        await self.detach()


async def run_process(controller, run, runtime, provider, *, recover):
    shutdown = asyncio.Event()
    loop = asyncio.get_running_loop()
    signals = (signal.SIGTERM, signal.SIGINT)
    for sig in signals:
        loop.add_signal_handler(sig, shutdown.set)
    try:
        return await supervise(
            controller, run, runtime, provider, recover=recover, shutdown=shutdown
        )
    finally:
        for sig in signals:
            loop.remove_signal_handler(sig)
