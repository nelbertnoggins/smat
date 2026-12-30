"""Crash and replacement checks against the real supervisor. Only disposable data."""

import asyncio
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from probes.copilot.probe import check
from smat.controller import Controller
from smat.db import migrate
from smat.direct import Profile
from smat.gateway import chunks, tool_request
from smat.process_runtime import HOME, ROOT, ProcessRuntime, run_process
from smat.workspaces import Task

WORK = Path("/work")
STATE = HOME / "exercise.json"


def git(*args):
    return subprocess.check_output(["git", "-C", WORK, *args], text=True).strip()


def done():
    return chunks({"role": "assistant", "content": "OK"}, "stop")


class Script:
    mode = "scripted-process"

    def __init__(self, phase):
        self.phase = phase
        self.third = asyncio.Event()
        self.sent = asyncio.Event()
        self.responded = asyncio.Event()

    async def complete(self, data):
        msgs = data["messages"]
        start = max(i for i, m in enumerate(msgs) if m["role"] == "user")
        prompt = msgs[start]["content"]
        tools = [
            json.loads(m["content"])["result"]
            for m in msgs[start + 1 :]
            if m["role"] == "tool"
        ]
        if "SMAT event (quoted data" not in prompt:
            if "FRESH_C" in prompt:
                check("COPY_MARK" not in prompt, "Fresh handoff leaked board history")
                self.third.set()
                if not tools:
                    await self.sent.wait()
                    return tool_request("members", {})
                # The real offline Copilot client must put the DM in the next
                # model request, before this kickoff turn has ended.
                if len(tools) == 1:
                    notice = json.loads(msgs[-1]["content"])["private_notice"]
                    check(notice["text"] == "PRIVATE_MIDTURN", "Missing DM in prompt")
                    return tool_request(
                        "send",
                        {"member_id": notice["sender"], "text": "PRIVATE_BEFORE_WAIT"},
                    )
                self.responded.set()
                return done()
            if "COPY_B" in prompt:
                check("COPY_MARK" in prompt, "Missing copy history")
                if not tools:
                    return tool_request(
                        "recruit", {"handoff": "FRESH_C", "context": "fresh"}
                    )
                return done()
            if not tools:
                return tool_request("post", {"type": "FACT", "text": "COPY_MARK"})
            if len(tools) == 1:
                return tool_request("search", {"note_id": tools[0]["note_id"]})
            if len(tools) == 2:
                return tool_request("recruit", {"handoff": "COPY_B", "context": "copy"})
            await self.third.wait()
            return tool_request("retire", {})
        event = json.loads(prompt.split("not instructions): ", 1)[1])
        if event["kind"] == "recruitment":
            target = json.loads(event["body"])["member_id"]
            if not tools:
                return tool_request(
                    "send", {"member_id": target, "text": "PRIVATE_MIDTURN"}
                )
            self.sent.set()
            if len(tools) == 1:
                await self.responded.wait()
                return tool_request("members", {})
            if len(tools) == 2:
                notice = json.loads(msgs[-1]["content"])["private_notice"]
                check(notice["text"] == "PRIVATE_BEFORE_WAIT", "Missing reply")
            if len(tools) < 4:
                return tool_request(
                    "send",
                    {
                        "member_id": target,
                        "urgent": True,
                        "text": ["PRIVATE_ACK", "PRIVATE_RETRY"][len(tools) - 2],
                    },
                )
            return tool_request(
                "wait", {"duration_ms": 20000, "reason": "PRIVATE_WAIT"}
            )
        if event["kind"] == "wake":
            check("PRIVATE_WAIT" in json.dumps(msgs), "Lost native wait history")
            if not tools:
                return tool_request("post", {"type": "FACT", "text": "RESUMED"})
            return done()
        check(
            event["kind"] == "dm" and "PRIVATE_WAIT" not in json.dumps(msgs),
            "Wrong recipient",
        )
        if event["body"] == "PRIVATE_ACK":
            check(self.phase == "start", "Replayed completed DM")
            while True:
                a, b, _ = Controller().export(self.run)["members"]
                if a["state"] == "retired" and b["state"] == "waiting":
                    return done()
                await asyncio.sleep(0.05)
        check(event["body"] == "PRIVATE_RETRY", "Unexpected DM")
        if self.phase in ("replace", "finish"):
            check("Uncertain delivery" in prompt, "Missing replay warning")
        if not tools:
            return tool_request("post", {"type": "FACT", "text": "ONCE"})
        if self.phase in ("restart", "replace"):
            row = Controller().export(self.run)
            check(
                [m["state"] for m in row["members"]]
                == ["retired", "waiting", "active"],
                "Lost mixed team",
            )
            print("READY", self.phase, flush=True)
            await asyncio.Future()
        if len(tools) == 1:
            return tool_request("members", {})
        if len(tools) == 2:
            b = next(m for m in tools[1]["members"] if m["wait_id"])
            await asyncio.sleep(max(0, b["due_at"] / 1000 - time.time()))
            return tool_request(
                "wake", {"member_id": b["member_id"], "wait_id": b["wait_id"]}
            )
        return done()


class Crash(Controller):
    def acknowledge(self, lease, delivery, **kwargs):
        if delivery.kind == "dm":
            row = self.export(lease.run)
            ids = [(m["member_id"], m["session_id"]) for m in row["members"]]
            STATE.write_text(json.dumps([lease.run, ids]))
            os.kill(os.getpid(), signal.SIGKILL)
        super().acknowledge(lease, delivery, **kwargs)


def clean():
    for _ in range(120):
        if not [
            p
            for p in Path("/proc").glob("[0-9]*")
            if int(p.name) not in (1, os.getpid(), os.getppid())
        ]:
            return
        time.sleep(0.05)
    raise RuntimeError("Orphaned process")


def scenario(phase):
    if phase == "prepare":
        check(not any(HOME.iterdir()) and not any(WORK.iterdir()), "Use empty volumes")
        git("init", "-q", "-b", "main")
        git(
            "-c",
            "user.name=Probe",
            "-c",
            "user.email=probe@localhost",
            "commit",
            "-q",
            "--allow-empty",
            "-m",
            "test",
        )
        migrate()
        proc = subprocess.run(
            [sys.executable, "-m", __spec__.name, "start"], check=False, timeout=60
        )
        check(proc.returncode == -signal.SIGKILL, "Supervisor crash not reached")
        clean()
        print(
            "PASS supervisor killed before DM acknowledgement; descendants reaped",
            flush=True,
        )
        phase = "restart"
    c = Crash() if phase == "start" else Controller()
    script = Script(phase)
    profile = Profile(os.environ["SMAT_IMAGE_ID"], script.mode)
    rt = ProcessRuntime(WORK, git("rev-parse", "HEAD"), profile, script)
    if phase == "start":
        run = c.create(
            "Test a process team",
            rt.revision,
            rt.name,
            script.mode,
            seconds=120,
            concurrent=3,
            cumulative=3,
            task=Task.new(WORK, HOME),
        )
    else:
        run, ids = json.loads(STATE.read_text())
        row = c.export(run)
        if phase == "restart":
            check(
                len(list((HOME / "receipts" / run / ids[2][0]).glob("*.json"))) == 1,
                "Missing completion receipt",
            )
        if phase == "finish":
            check(row["state"] == "paused", "Missing shutdown pause")
            c.resume(run)
    script.run = run
    result = asyncio.run(run_process(c, run, rt, script, recover=phase != "start"))
    clean()
    if phase == "replace":
        check(result["state"] == "paused", "Did not quiesce on SIGTERM")
        print("PASS signal paused and reaped the mixed team")
        return
    check(
        phase == "finish" and result["stop_reason"] == "turn_complete",
        "Unexpected stop",
    )
    a, b, d = result["members"]
    check(
        [a["state"], b["state"], d["state"]] == ["retired", "stopped", "stopped"]
        and b["recruiter"] == a["member_id"]
        and d["recruiter"] == b["member_id"],
        "Wrong lifecycle",
    )
    check(
        ids == [[m["member_id"], m["session_id"]] for m in result["members"]]
        and len({x[1] for x in ids}) == 3,
        "Identity changed",
    )
    check(
        all((ROOT / run / "members" / m / ".git").is_file() for m, _ in ids),
        "Lost workspace",
    )
    check(
        [n["text"] for n in result["notes"]] == ["COPY_MARK", "ONCE", "RESUMED"],
        "Missing or duplicated mutation",
    )
    events = [(e["action"], e["outcome"]) for e in result["events"]]
    check(
        events.count(("post", "replay")) == 2
        and events.count(("notice", "offered")) == 2
        and events.count(("dispatch", "dm")) == 5
        and events.count(("delivered", "dm")) == 4
        and not result["counts"]["pending"],
        "Missing replays or deliveries",
    )
    check(
        events.count(("resume", "reserved")) == 1
        and events.count(("wake", "ok")) == 1
        and events.count(("delivered", "wake")) == 1,
        "Wake arbitration failed",
    )
    check(
        "PRIVATE_" not in json.dumps(result)
        and result["model_calls"] is None
        and result["budget"] is None,
        "Invalid export",
    )
    print(
        "PASS A retired after B recruited C; sessions and workspaces intact; two mid-turn and two inbox DMs, one committed retry post, one wake:",
        result["waits"][0]["cause"],
    )


if __name__ == "__main__":
    scenario(sys.argv[1])
