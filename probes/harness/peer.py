"""Minimal ACP probe. Stop the CLI and check the process group before declaring wait."""

import asyncio
import json
import os
import signal
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID

from probes.copilot.build import VERSION
from probes.copilot.probe import Acp, check

from .fixture import TOOLS, Channel, profile

ROOT = Path("/smat-home/tasks/probe")


class Peer(Acp):
    denied = 0

    async def send(self, method, params, **fields):
        # Compare immediate cancellation (A) with a busy dispatcher (B).
        if method == "session/cancel" and self.name == "B":
            await asyncio.sleep(0.1)
        await super().send(method, params, **fields)

    async def request(self, msg):
        check(msg["method"] == "session/request_permission", "Unexpected ACP callback")
        check(msg["params"]["sessionId"] == self.sid, "Wrong permission recipient")
        check(
            msg["params"]["toolCall"]["toolCallId"] == "call_members",
            "Unexpected tool permission",
        )
        self.denied += 1
        response = {
            "jsonrpc": "2.0",
            "id": msg["id"],
            "result": {"outcome": {"outcome": "cancelled"}},
        }
        self.process.stdin.write((json.dumps(response) + "\n").encode())
        await self.process.stdin.drain()

    async def turn(self, text):
        wait = text == "SUSPEND"
        result = await self.call(
            "session/prompt",
            {"sessionId": self.sid, "prompt": [{"type": "text", "text": text}]},
            cancel_at_marker="call_wait" if wait else None,
        )
        if wait:
            check(result["stopReason"] == "cancelled", "Cancellation lost the race")
            self.receipt(self.channel.wait)
            return
        check(result["stopReason"] == "end_turn", "Unexpected stop")
        if text == "DENY":
            check(
                any(
                    u.get("toolCallId") == "call_members"
                    and u.get("status") == "failed"
                    for u in self.updates
                ),
                "Denied tool did not fail",
            )
            return
        body = "".join(
            u["content"]["text"]
            for u in self.updates
            if u["sessionUpdate"] == "agent_message_chunk"
        )
        check(body == "VISIBLE_" + self.name, "Wrong visible ACP message")
        return body

    def receipt(self, wait):
        check(
            wait
            and any(
                u.get("status") == "completed"
                and u.get("toolCallId") == "call_wait"
                and json.loads(u["rawOutput"]["content"]) == {"result": wait}
                for u in self.updates
            ),
            "Missing ACP wait result",
        )


def command(channel):
    config = {
        "mcpServers": {
            "smat": {
                "type": "stdio",
                "command": "python",
                "args": ["-I", "/opt/smat/probes/harness/fixture.py"],
                "env": {
                    "PROBE_CHANNEL": f"http://127.0.0.1:{channel.server_port}/{channel.secret}"
                },
                "tools": ["*"],
                "deferTools": "never",
            }
        }
    }
    return [
        "copilot",
        "--acp",
        "--stdio",
        "--no-auto-update",
        "--disable-client-telemetry",
        "--sync-session=off",
        "--disable-builtin-mcps",
        "--no-ask-user",
        "--no-custom-instructions",
        "--available-tools",
        *("smat-" + name for name in TOOLS),
        "--allow-tool=smat(send)",
        "--allow-tool=smat(wait)",
        "--allow-tool=smat(recruit)",
        "--additional-mcp-config=" + json.dumps(config),
    ]


async def stop(process):
    process.stdin.close()
    try:
        await asyncio.wait_for(process.wait(), timeout=5)
    except TimeoutError:
        os.killpg(process.pid, signal.SIGKILL)
        await process.wait()
        raise RuntimeError("Copilot did not exit on EOF") from None
    for _ in range(50):
        try:
            os.killpg(process.pid, 0)
        except ProcessLookupError:
            return
        await asyncio.sleep(0.02)
    raise RuntimeError("Orphaned peer process group")


@asynccontextmanager
async def peer(member, checkpoint=None):
    cwd = ROOT / member
    with Channel(member) as channel:
        proc = await asyncio.create_subprocess_exec(
            *command(channel),
            cwd=cwd,
            env={k: os.environ[k] for k in ("HOME", "PATH")}
            | profile("loopback", channel.server_port),
            start_new_session=True,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            limit=2**20,
        )
        try:
            client = Peer(proc, member)
            client.channel = channel
            hello = await client.call(
                "initialize", {"protocolVersion": 1, "clientCapabilities": {}}
            )
            check(
                hello["agentInfo"]["version"] == VERSION
                and hello["agentCapabilities"]["loadSession"],
                "Incompatible CLI",
            )
            args = {"cwd": str(cwd), "mcpServers": []}
            if checkpoint is None:
                client.sid = (await client.call("session/new", args))["sessionId"]
                UUID(client.sid)
            else:
                client.sid = checkpoint["sid"]
                await client.call("session/load", args | {"sessionId": client.sid})
                client.receipt(checkpoint["wait"])
            yield client
        finally:
            try:
                await stop(proc)
            finally:
                await asyncio.to_thread(channel.shutdown)
            if channel.failure:
                raise channel.failure
