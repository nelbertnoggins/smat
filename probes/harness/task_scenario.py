"""Stage 9. Only inside disposable volumes on the internal probe network."""

import asyncio
import json
import os
import sys
from pathlib import Path

from probes.copilot.probe import check
from smat.controller import Controller
from smat.db import migrate
from smat.direct import Profile
from smat.gateway import tool_request
from smat.process_runtime import HOME, ProcessRuntime, run_process
from smat.workspaces import Task, git

from .process_scenario import clean, done

WORK = Path("/work")
STATE = HOME / "scenario.json"
CITE = "https://arxiv.org/abs/2612.34628v1"
REPORT = {
    "name": "paper.md",
    "text": "Team notes [1]\n\n[1] " + CITE,
    "sources": [CITE],
    "expected_version": 0,
}


class Script:
    mode = "scripted-process"

    def __init__(self, phase):
        self.phase = phase
        self.merged = asyncio.Event()
        self.conflict_seen = False

    async def complete(self, data):
        msgs = data["messages"]
        start = max(i for i, m in enumerate(msgs) if m["role"] == "user")
        prompt = msgs[start]["content"]
        tools = [
            json.loads(m["content"].removeprefix("MCP server 'smat': "))
            for m in msgs[start + 1 :]
            if m["role"] == "tool"
        ]
        i = len(tools)
        if self.phase == "report":
            if not tools:
                return tool_request("files", {"path": "input.txt"})
            check(tools[0]["result"]["text"] == "SMAT", "Unexpected source")
            if i == 1:
                return tool_request("post", {"type": "FACT", "text": "draft"})
            if i == 2:
                return tool_request(
                    "edit",
                    {
                        "note_id": tools[1]["result"]["note_id"],
                        "expected_version": 1,
                        "text": "verified",
                    },
                )
            if i == 3:
                return tool_request("post", {"type": "CLAIM", "text": "unfinished"})
            if i == 4:
                return tool_request("publish", REPORT)
            return done()
        if self.phase == "continue":
            if not tools:
                return tool_request("search", {"types": ["FACT", "CLAIM"]})
            check(
                [n["text"] for n in tools[0]["result"]["notes"]] == ["verified"],
                "Stale notes or claims",
            )
            if i == 1:
                return tool_request("artifacts", {"name": "paper.md"})
            report = tools[1]["result"]
            check(
                report["sources"] == [CITE] and report["text"] == REPORT["text"],
                "Missing source or report",
            )
            if i == 2:
                return tool_request(
                    "publish",
                    REPORT
                    | {"expected_version": 1, "text": "Reviewed: " + report["text"]},
                )
            return done()
        index = next(j for j, m in enumerate(self.ids) if m in prompt)
        if not tools:
            return tool_request("files", {"path": "one"})
        if i == 1:
            expected = "base"
            if self.phase == "recover":
                check("Uncertain delivery" in prompt, "Missing retry warning")
                expected = ["first", "base", "conflict"][index]
            check(
                tools[0]["result"]["text"] == expected, "Wrong committed file on branch"
            )
            return tool_request(
                "commit",
                {
                    "expected_head": self.task.revision,
                    "message": "peer work",
                    "files": [
                        {
                            "path": ["one", "two", "one"][index],
                            "text": ["first", "second", "conflict"][index],
                        }
                    ],
                },
            )
        if i == 2:
            if index == 2 and self.phase == "integrate":
                await self.merged.wait()
                print("READY restart", flush=True)
                await asyncio.Future()
            return tool_request("integrate", {"commit": tools[1]["result"]["commit"]})
        if index == 2:
            check(tools[2]["error"]["code"] == "MERGE_CONFLICT", "Missing conflict")
            self.conflict_seen = True
        else:
            check("integrated" in tools[2]["result"], "Independent change rejected")
            if (
                git(self.task.repo, "ls-tree", "--name-only", "integration")
                == "one\ntwo"
                and git(self.task.repo, "show", "integration:one") == "first"
            ):
                self.merged.set()
        return done()


def scenario(phase):
    controller = Controller()
    profile = Profile(os.environ["SMAT_IMAGE_ID"], Script.mode)
    script = Script(phase)
    if phase == "report":
        check(
            not any(WORK.iterdir()) and not any(HOME.iterdir()),
            "Use only disposable volumes",
        )
        migrate()
        (WORK / "input.txt").write_text("SMAT")
        task = Task.new(WORK, HOME, output=True)
    elif phase == "integrate":
        check(os.statvfs(WORK).f_flag & os.ST_RDONLY, "Source must be read only")
        task = Task.new(WORK, HOME)
    else:
        previous = controller.export(STATE.read_text())
        task = Task.reopen(WORK, HOME, previous, continuing=phase == "continue")
    if phase != "recover":
        n = 3 if phase == "integrate" else 1
        rid = controller.create(
            phase,
            task.revision,
            profile.name,
            script.mode,
            task=task,
            initial=n,
            concurrent=n,
            cumulative=n,
        )
        STATE.write_text(rid)
    else:
        rid = previous["run_id"]
    script.ids = [m["member_id"] for m in controller.export(rid)["members"]]
    script.task = task
    rt = ProcessRuntime(WORK, task.revision, profile, script, task)
    result = asyncio.run(
        run_process(controller, rid, rt, script, recover=phase == "recover")
    )
    clean()
    check(result["stop_reason"] == "turn_complete", "Unexpected stop")
    if phase == "report":
        doc = result["task"]["artifacts"][0]
        check((WORK / doc["output"]).read_text() == REPORT["text"], "Missing output")
        print("PASS report and source published without a Git repository")
    elif phase == "continue":
        a, b = previous["members"][0], result["members"][0]
        check(
            a["session_id"] != b["session_id"] and a["member_id"] != b["member_id"],
            "Identity reused",
        )
        doc = result["task"]["artifacts"][0]
        check(
            doc["version"] == 2
            and "output" not in doc
            and len(list(WORK.iterdir())) == 2,
            "Stale grant or lost publication",
        )
        print(
            "PASS continued with current notes and citation, new identities, no old grant or claim"
        )
        git(WORK, "init", "-b", "main")
        (WORK / "one").write_text("base")
        git(WORK, "add", "one")
        git(WORK, "commit", "-m", "source")
        (WORK / "one").write_text("staged")
        git(WORK, "add", "one")
        (WORK / "one").write_text("dirty")
    else:
        check(phase == "recover", "Missing restart")
        check(script.conflict_seen, "Peer never received conflict")
        check(
            any(
                e["action"] == "commit" and e["outcome"] == "replay"
                for e in result["events"]
            ),
            "Missing commit replay",
        )
        check(
            [m["session_id"] for m in previous["members"]]
            == [m["session_id"] for m in result["members"]],
            "Session changed",
        )
        check(
            git(task.repo, "show", "integration:one") == "first"
            and git(task.repo, "show", "integration:two") == "second",
            "Lost integration",
        )
        check(
            any(e["outcome"] == "MERGE_CONFLICT" for e in result["events"]),
            "No conflict reported",
        )
        check(
            (task.member(script.ids[2]) / "one").read_text() == "conflict",
            "Lost peer work",
        )
        check(
            git(WORK, "show", ":one") == "staged"
            and (WORK / "one").read_text() == "dirty"
            and not (WORK / "two").exists(),
            "Source changed",
        )
        print(
            "PASS two changes merged; conflict surfaced after cold restart; source checkout and all branches preserved"
        )


if __name__ == "__main__":
    scenario(sys.argv[1])
