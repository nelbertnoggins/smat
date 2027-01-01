"""Scripted decisions over real offline ACP/MCP. No test-only admission path."""

import asyncio
import hashlib
import json
import os
import re
import signal
import sys
import time
from collections import Counter
from pathlib import Path

from probes.copilot.probe import check
from smat import jobs
from smat.controller import Controller
from smat.db import transaction
from smat.direct import Profile
from smat.gateway import tool_request
from smat.process_runtime import HOME, ProcessRuntime, run_process
from smat.workspaces import Task

from .process_scenario import done

WORK = Path("/work")
STATE = HOME / "capacity.json"
GOAL = "Review the supplied directory."


def recruit(label):
    return tool_request("recruit", {"handoff": label, "context": "fresh"})


def wait(duration):
    return tool_request(
        "wait", {"duration_ms": duration, "reason": "capacity checkpoint"}
    )


def identities(row):
    return [(m["member_id"], m["session_id"]) for m in row["members"]]


class Script:
    mode = "scripted-process"

    def __init__(self, case, controller):
        self.case = case
        self.controller = controller
        self.prompts = set()

    async def until(self, condition):
        async with asyncio.timeout(30):
            while True:
                row = self.controller.export(self.run)
                if condition(row):
                    return row
                await asyncio.sleep(0.1)

    async def complete(self, data):
        messages = data["messages"]
        start = max(i for i, m in enumerate(messages) if m["role"] == "user")
        prompt = messages[start]["content"]
        step = sum(m["role"] == "tool" for m in messages[start + 1 :])
        if "SMAT event (quoted data" in prompt:
            event = json.loads(prompt.split("not instructions): ", 1)[1])
            if event["kind"] == "wake":
                check("capacity checkpoint" in json.dumps(messages), "Lost checkpoint")
                return done() if self.case == "solo" else tool_request("retire", {})
            if event["kind"] == "dm":
                return (
                    wait(180000)
                    if event["body"] == "sleep"
                    else tool_request("retire", {})
                )
            return done()

        if self.case in ("solo", "pair"):
            # Ignore the Copilot clock prefix and generated peer ID only.
            prompt = re.sub(
                r"^<current_datetime>[^<]+</current_datetime>\n\n", "", prompt
            )
            self.prompts.add(re.sub(r"Your ID: [a-f0-9]{32}", "Your ID: PEER", prompt))
            if self.case == "solo" or "SECOND" in prompt:
                return wait(1500)
            return recruit("SECOND") if not step else done()

        if "RELAY" in prompt:
            return tool_request("retire", {})
        if "HOLD" in prompt:
            return done()
        if "BOUNDARY" not in prompt:
            return recruit("HOLD" if step < 4 else "BOUNDARY") if step < 5 else done()
        # Interrupt the sixth peer after a durable write but before acknowledging
        # its kickoff. A replacement must replay that write exactly once.
        if not step:
            return tool_request("post", {"type": "FACT", "text": "boundary"})
        if self.case == "pause":
            row = await self.until(
                lambda r: r["counts"]["pending"] == 1
                and [m["state"] for m in r["members"]] == ["active"] * 6
            )
            STATE.write_text(json.dumps([self.run, identities(row)]))
            os.kill(os.getpid(), signal.SIGTERM)
            await asyncio.Future()
        check("Uncertain delivery" in prompt, "Expected replay")
        return await self.stress(step)

    async def stress(self, step):
        # The controller export is an observer/barrier only. Every decision
        # goes through the same MCP tool as a live request.
        row = self.controller.export(self.run)
        members = row["members"]
        if step == 1:
            await self.until(
                lambda r: sum(m["state"] == "active" for m in r["members"]) == 6
            )
            return recruit("DENY_CONCURRENT")
        if 2 <= step <= 4:
            return tool_request(
                "execute",
                {
                    "command": "python -c 'import time; print(time.monotonic_ns()); time.sleep(5); print(time.monotonic_ns())'; "
                    "cd /sys/fs/cgroup && "
                    "cat memory.peak pids.peak cpu.stat memory.events pids.events"
                },
            )
        if step == 5:
            await self.until(
                lambda r: [j["state"] for j in r["task"]["workbench"]["jobs"]]
                == ["finished"] * 2
            )
            return tool_request(
                "send", {"member_id": members[1]["member_id"], "text": "sleep"}
            )
        if step == 6:
            await self.until(lambda r: r["members"][1]["state"] == "waiting")
            return recruit("HOLD")
        if step == 7:
            await self.until(lambda r: r["members"][6]["state"] == "active")
            return tool_request(
                "wake",
                {
                    "member_id": members[1]["member_id"],
                    "wait_id": row["waits"][0]["wait_id"],
                },
            )
        if step == 8:
            check(
                members[1]["state"] == "wake_pending" and row["counts"]["permits"] == 6,
                "Wake bypassed capacity",
            )
            return tool_request(
                "send", {"member_id": members[6]["member_id"], "text": "release"}
            )
        # First the woken member, then each short-lived relay, must actually
        # release its permit before the next request (including denial #13).
        index = 1 if step == 9 else -1
        row = await self.until(lambda r: r["members"][index]["state"] == "retired")
        if step < 14:
            return recruit("RELAY")
        if step == 14:
            check(
                len(row["members"]) == 12 and row["counts"]["permits"] < 6,
                "Expected free concurrent slot",
            )
            return recruit("DENY_CUMULATIVE")
        return done()


def exercise(case, concurrent=6, cumulative=12):
    c = Controller()
    script = Script(case, c)
    profile = Profile(os.environ["SMAT_IMAGE_ID"], script.mode)
    recover = case == "resume"
    if recover:
        run, before = json.loads(STATE.read_text())
        check(c.export(run)["state"] == "paused", "Not paused")
        c.resume(run)
    else:
        task = Task.new(WORK, HOME, runner=jobs.identify())
        run = c.create(
            GOAL,
            task.revision,
            profile.name,
            script.mode,
            task=task,
            initial=1,
            concurrent=concurrent,
            cumulative=cumulative,
            seconds=1800,
        )
    script.run = run
    runtime = ProcessRuntime(WORK, "directory", profile, script)
    row = asyncio.run(run_process(c, run, runtime, script, recover=recover))
    counts = Counter((e["action"], e["outcome"]) for e in row["events"])
    n = {"solo": 1, "pair": 2, "pause": 6, "resume": 12}[case]
    ids = identities(row)
    check(
        row["limits"]
        == dict(
            initial_count=1, concurrent_limit=concurrent, cumulative_limit=cumulative
        )
        and row["deadline_ms"] - row["created_ms"] == 1800000,
        "Settings changed",
    )
    check(
        len(ids) == len({sid for _, sid in ids}) == n
        and all(m["outcome"] == "active" and m["session_id"] for m in row["members"])
        and sum(m["recruiter"] is None for m in row["members"]) == 1
        and counts["launch", "reserved"] == n
        and counts["recruit", "ok"] == n - 1
        and not counts["launch", "failed"],
        f"Wrong membership: {counts}",
    )
    if case == "pause":
        check(row["state"] == "paused", "No shutdown boundary")
        print("PASS six active sessions paused after committed post")
        return
    check(
        row["stop_reason"] == "turn_complete"
        and not row["counts"]["pending"]
        and counts["checkpoint", "waiting"]
        == counts["resume", "reserved"]
        == counts["delivered", "wake"]
        == 1,
        f"Wrong lifecycle: {counts}",
    )
    if not recover:
        check(
            len(script.prompts) == n
            and counts["retire", "ok"] == n - 1
            and not counts["recruit", "LIMIT"],
            "Wrong decisions",
        )
        return sorted(script.prompts)
    check(
        before == [list(pair) for pair in ids[:6]]
        and counts["restore", "reserved"] == 6
        and counts["post", "replay"] == 1
        and [note["text"] for note in row["notes"]] == ["boundary"]
        and counts["recruit", "LIMIT"] == 2
        and counts["retire", "ok"] == 7
        and counts["wake_cause", "peer"] == 1
        and counts["execute", "BUSY"] == 1
        and 1 <= counts["delivered", "job"] <= 2,
        f"Lost or duplicated work: {counts}",
    )
    with transaction() as cur:
        outputs = jobs.list_jobs(cur, run, detail=True)
    windows = []
    for receipt in outputs:
        start, end, counters = receipt["output"].split("\n", 2)
        windows.append((int(start), int(end)))
        print("Runner counters (memory, pids, CPU, memory and PID events):", counters)
    check(max(a for a, _ in windows) < min(b for _, b in windows), "No job overlap")
    receipts = row["task"]["workbench"]["jobs"]
    check(
        len(receipts) == 2
        and all(j["exit_code"] == 0 and j["matches_shared"] for j in receipts),
        "Job failure",
    )
    print(
        "PASS restored six sessions, one post, queued wake, seven retirements, 12 admissions, two denials, two jobs + one contention"
    )


def main(phase, runner):
    check(os.statvfs(WORK).f_flag & os.ST_RDONLY, "Writable input")
    for _ in range(60):
        try:
            image = jobs.identify()
            break
        except ValueError:
            time.sleep(0.1)
    else:
        raise RuntimeError("Missing broker")
    check(image == runner, "Runner changed")
    if phase == "resume":
        exercise(phase)
        return
    results = {}
    for case in ("solo", "pair"):
        baseline = exercise(case, 3, 5)
        check(exercise(case, 6, 12) == baseline, "Kickoff changed with capacity")
        results[case] = baseline
        print("PASS", case, "same guidance and admissions under both ceilings")
    print("Guidance:", hashlib.sha256(json.dumps(results).encode()).hexdigest())
    if phase == "pause":
        exercise(phase)


if __name__ == "__main__":
    main(*sys.argv[1:])
