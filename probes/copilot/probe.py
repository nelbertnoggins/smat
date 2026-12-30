"""Test real Copilot CLI sessions in disposable, offline Docker workers."""

import asyncio
import json
import subprocess
import uuid
from contextlib import asynccontextmanager, contextmanager

from smat.handoff import Entry, kickoff

from .build import IMAGE, VERSION


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=30).strip()


@contextmanager
def volume():
    name = docker("volume", "create", "--label", "smat.probe=true")
    try:
        yield name
    finally:
        docker("volume", "rm", name)


class Acp:
    """Minimal sequential ACP client for the probe, not the production dispatcher."""

    def __init__(self, process, name):
        self.process = process
        self.name = name
        self.seq = 0
        self.updates = []

    def requests(self):
        raw = docker("exec", self.name, "cat", "/tmp/requests.jsonl")
        return [json.loads(line) for line in raw.splitlines()]

    async def send(self, method, params, **fields):
        message = dict(jsonrpc="2.0", method=method, params=params, **fields)
        self.process.stdin.write((json.dumps(message) + "\n").encode())
        await self.process.stdin.drain()

    async def request(self, msg):
        raise RuntimeError(f"Unexpected ACP request: {msg['method']}")

    async def call(self, method, params, *, cancel_at_marker=None):
        self.seq += 1
        self.updates.clear()
        async with asyncio.timeout(30):
            await self.send(method, params, id=self.seq)
            while line := await self.process.stdout.readline():
                msg = json.loads(line)
                if "method" in msg:
                    if "id" in msg:
                        await self.request(msg)
                        continue
                    if msg["method"] == "session/update":
                        update = msg["params"]["update"]
                        self.updates.append(update)
                        if (
                            cancel_at_marker
                            and update.get("toolCallId") == cancel_at_marker
                            and update.get("status") == "completed"
                        ):
                            await self.send(
                                "session/cancel", {"sessionId": params["sessionId"]}
                            )
                            cancel_at_marker = None
                    continue
                check(msg["id"] == self.seq, "Mismatched ACP response")
                check("result" in msg, f"{method}: {msg.get('error')}")
                check(not cancel_at_marker, "Tool boundary was never reached")
                return msg["result"]
            raise RuntimeError(f"Copilot exited during {method}")

    async def prompt(self, text, *, suspend=False):
        result = await self.call(
            "session/prompt",
            {"sessionId": self.sid, "prompt": [{"type": "text", "text": text}]},
            cancel_at_marker="call_marker" if suspend else None,
        )
        check(
            result["stopReason"] == ("cancelled" if suspend else "end_turn"),
            f"Unexpected completion: {result}",
        )


@asynccontextmanager
async def worker(image, home, sid=None):
    name = "smat-probe-" + uuid.uuid4().hex
    process = await asyncio.create_subprocess_exec(
        "docker",
        "run",
        "--name",
        name,
        "--network=none",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--memory=1g",
        "--pids-limit=128",
        "--cpus=1",
        "--read-only",
        "--tmpfs=/tmp:rw,size=128m",
        "-v",
        f"{home}:/member",
        "-i",
        image,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        limit=2**20,
    )
    try:
        client = Acp(process, name)
        hello = await client.call(
            "initialize", {"protocolVersion": 1, "clientCapabilities": {}}
        )
        check(hello["agentInfo"]["version"] == VERSION, "Wrong Copilot version")
        check(hello["agentCapabilities"].get("loadSession"), "No session/load support")
        args = {"cwd": "/member/work", "mcpServers": []}
        if sid is None:
            client.sid = (await client.call("session/new", args))["sessionId"]
        else:
            await client.call("session/load", dict(args, sessionId=sid))
            client.sid = sid
        yield client
    finally:
        process.stdin.close()
        try:
            await asyncio.wait_for(process.wait(), timeout=5)
        except TimeoutError:
            pass
        finally:
            docker("rm", "-f", name)
            await process.wait()


def inspect_requests(client, expected):
    rows = client.requests()
    accepted = [row["request"] for row in rows if not row["fenced"]]
    check(len(accepted) == expected, f"Unexpected request count: {len(accepted)}")
    for row in rows:
        data = row["request"]
        check(not row["token_visible"], "MCP credential in provider prompt")
        check(data["max_tokens"] == 512, "Missing output bound")
        check(data["model"] == "gpt-4.1", "Unexpected model")
        tools = [t["function"]["name"] for t in data["tools"]]
        check(tools == ["smat-marker"], f"Unexpected tools: {tools}")
    return accepted[-1]["messages"], len(rows) - expected


def has_tool(updates):
    return any(
        u.get("toolCallId") == "call_marker"
        and u.get("status") == "completed"
        and u.get("rawOutput", {}).get("content") == "TOOL_RESULT_A"
        for u in updates
    )


async def run():
    image = docker("image", "inspect", "--format", "{{.Id}}", IMAGE)
    print(f"Copilot {VERSION}, image {image}")
    with volume() as home, volume() as peer_home:
        async with worker(image, home) as a:
            await a.prompt("SHARED_A")
            public = "".join(
                u["content"]["text"]
                for u in a.updates
                if u["sessionUpdate"] == "agent_message_chunk"
            )
            check(public == "PROBE_OK", "Missing assistant response")
            await a.prompt("START_A PRIVATE_A", suspend=True)
            check(has_tool(a.updates), "Missing MCP result")
            _, denied = inspect_requests(a, 2)
            print(
                f"PASS: MCP tool, ACP cancellation, {denied} follow-up request(s) blocked"
            )

        # No container or live inference path for A between these two leases.
        transcript = (
            Entry("user", "SHARED_A", True),
            Entry("assistant", public, True),
            Entry("user", "START_A PRIVATE_A"),
            Entry("tool", "TOOL_RESULT_A"),
        )
        async with worker(image, peer_home) as b:
            check(a.sid != b.sid, "Reused conversation ID")
            await b.prompt(
                kickoff("HANDOFF_B", "copy", history=transcript, max_bytes=1024)
            )
            messages, _ = inspect_requests(b, 1)
            body = json.dumps(messages)
            for marker in ("HANDOFF_B", "SHARED_A", public):
                check(marker in body, f"Missing approved context: {marker}")
            check(
                "PRIVATE_A" not in body and "TOOL_RESULT_A" not in body,
                "Private data copied to B",
            )
            print("PASS: separate recruit session, approved history only")

        async with worker(image, home, a.sid) as restored:
            check(has_tool(restored.updates), "Session reload lost the MCP result")
            await restored.prompt("WAKE_A")
            messages, _ = inspect_requests(restored, 1)
            check(
                any(
                    m["role"] == "tool" and m["content"] == "TOOL_RESULT_A"
                    for m in messages
                ),
                "Provider missing tool result",
            )
            body = json.dumps(messages)
            check(
                "PRIVATE_A" in body and "WAKE_A" in body and "HANDOFF_B" not in body,
                "Session history mismatch",
            )
            print(
                "PASS: replacement container restored original private session and tool result"
            )


if __name__ == "__main__":
    asyncio.run(run())
