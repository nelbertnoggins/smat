"""Offline MCP control for the real stdio broker; scripted decisions and HTTPS."""

import asyncio
import json
import os
from pathlib import Path
from unittest.mock import patch

from probes.copilot.probe import check
from smat import jobs
from smat.acquisition import Tooling
from smat.controller import Controller
from smat.direct import Profile
from smat.gateway import tool_request
from smat.process_runtime import HOME, ProcessRuntime, run_process
from smat.workspaces import Task

from .environment_test import WHEEL, WHEEL_SHA256, fixture
from .process_scenario import done

INDEX = "https://pypi.org/pypi/sample-cli/1.0/json"
URL = "https://files.pythonhosted.org/packages/" + WHEEL


class Script:
    mode = "scripted-process"
    verified = False

    async def complete(self, data):
        msgs = data["messages"]
        start = max(i for i, m in enumerate(msgs) if m["role"] == "user")
        prompt = msgs[start]["content"]
        replies = [
            json.loads(m["content"])["result"]
            for m in msgs[start + 1 :]
            if m["role"] == "tool"
        ]
        if "SMAT event (quoted data" not in prompt:
            if not replies:
                return tool_request("acquire", {"url": INDEX, "metadata": True})
            return done()
        event = json.loads(prompt.split("not instructions): ", 1)[1])
        check(event["kind"] == "job", "Missing job notification")
        key = json.loads(event["body"])["job"]
        if not replies:
            return tool_request("job", {"job": key})
        result = replies[0]
        check(result["state"] == "finished", "Job did not finish")
        if result["operation"] == "acquire" and result["parameters"]["metadata"]:
            if len(replies) == 1:
                return tool_request("inventory", {"metadata": key})
            if len(replies) == 2:
                return tool_request("acquire", json.loads(replies[1]["untrusted_text"]))
        elif len(replies) == 1:
            if result["operation"] == "acquire":
                return tool_request(
                    "install",
                    {
                        "files": {WHEEL: key},
                        "command": "python -I -m pip --isolated install --no-index "
                        "--find-links=. --no-cache-dir --no-compile "
                        "--target /tmp/smat-tools sample-cli",
                    },
                )
            if result["operation"] == "install":
                return tool_request(
                    "execute",
                    {"environment": result["environment"], "command": "sample-cli"},
                )
            check(
                result["exit_code"] == 0 and result["output"] == "sample-cli 1.0\n",
                "Unexpected tool output",
            )
            self.verified = True
        return done()


def main():
    script = Script()
    work = Path("/work")
    task = Task.new(
        work, HOME, runner=jobs.identify(), kind="output",
        tooling=Tooling(acquire=True, install=True, reuse=True),
    )
    profile = Profile(os.environ["SMAT_IMAGE_ID"], script.mode)
    controller = Controller()
    run = controller.create(
        "Offline MCP tooling check", task.revision, profile.name, script.mode, task=task
    )
    runtime = ProcessRuntime(work, task.revision, profile, script, task)
    wheel = fixture()
    responses = {
        INDEX: json.dumps({"url": URL, "sha256": WHEEL_SHA256, "max_bytes": len(wheel)}).encode(),
        URL: wheel,
    }
    with patch("smat.sources._chunks", side_effect=lambda url, *a, **kw: [responses.pop(url)]):
        record = asyncio.run(run_process(controller, run, runtime, script, recover=False))
    receipts = record["task"]["workbench"]["jobs"]
    check(
        script.verified and not responses and len(receipts) == 4
        and receipts[0]["matches_shared"] and receipts[2]["sha256"] == WHEEL_SHA256,
        "Missing MCP verification",
    )
    check(not list(work.iterdir()), "Unexpected output on operator mount")
    print("PASS MCP registry metadata, pinned wheel, offline pip and sample-cli via broker")


if __name__ == "__main__":
    main()
