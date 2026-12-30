"""One real MCP round trip with scripted decisions, in the disposable launcher app."""

import asyncio
import json
import os
import time
from pathlib import Path

from probes.copilot.probe import check
from smat import jobs
from smat.controller import Controller
from smat.direct import Profile
from smat.gateway import tool_request
from smat.process_runtime import HOME, ProcessRuntime, run_process
from smat.workspaces import Task

from .process_scenario import done


class Script:
    mode = "scripted-process"
    verified = False

    async def complete(self, data):
        msgs = data["messages"]
        start = max(i for i, m in enumerate(msgs) if m["role"] == "user")
        prompt = msgs[start]["content"]
        tools = [
            json.loads(m["content"])["result"]
            for m in msgs[start + 1 :]
            if m["role"] == "tool"
        ]
        if "SMAT event (quoted data" in prompt:
            event = json.loads(prompt.split("not instructions): ", 1)[1])
            check(event["kind"] == "job", "Expected job notification")
            if not tools:
                return tool_request("job", {"job": json.loads(event["body"])["job"]})
            check(
                tools[0]["exit_code"] == 0 and tools[0]["output"] == "isolated\n",
                "Unexpected command result",
            )
            self.verified = True
            return done()
        if not tools:
            return tool_request("view", {})
        if len(tools) == 1:
            return tool_request(
                "amend",
                {
                    "version": tools[0]["version"],
                    "edits": [{"path": "draft", "text": "isolated\n"}],
                },
            )
        if len(tools) == 2:
            return tool_request(
                "execute",
                {
                    "command": "test ! -e /smat-home && test ! -e /work && cat draft",
                    "version": tools[1]["version"],
                },
            )
        return done()


def main():
    for _ in range(50):
        try:
            image = jobs.identify()
            break
        except ValueError:
            time.sleep(0.1)
    else:
        raise RuntimeError("Missing runner")
    script = Script()
    work = Path("/work")
    task = Task.new(work, HOME, runner=image, kind="output")
    profile = Profile(os.environ["SMAT_IMAGE_ID"], script.mode)
    controller = Controller()
    run = controller.create(
        "Offline MCP check", task.revision, profile.name, script.mode, task=task
    )
    runtime = ProcessRuntime(work, task.revision, profile, script, task)
    record = asyncio.run(run_process(controller, run, runtime, script, recover=False))
    receipts = record["task"]["workbench"]["jobs"]
    check(
        script.verified and len(receipts) == 1 and receipts[0]["matches_shared"],
        "No verified job",
    )
    check(not (work / "draft").exists(), "Edited operator mount")
    print("PASS MCP draft, isolated job and completion inbox through the runner broker")


if __name__ == "__main__":
    main()
