"""Real pinned Copilot CLI skill discovery and MCP dispatch with an offline model."""

import json
import os
import subprocess
import sys
import threading
from http.server import HTTPServer

from smat.direct import Profile
from smat.gateway import chunks, tool_request
from smat.skill import arguments

from .fixture import Handler


class Chat(HTTPServer):
    wait = None
    failure = None
    result = None
    seen = False

    def complete(self, data):
        messages = data["messages"]
        names = [t["function"]["name"] for t in data["tools"]]
        self.seen |= "Never send the surrounding conversation" in json.dumps(messages)
        print(
            "Launcher tools",
            names,
            "skill loaded:",
            self.seen,
            flush=True,
            file=sys.stderr,
        )
        if not self.seen:
            if any(m["role"] == "tool" for m in messages):
                raise ValueError("Skill missing")
            return tool_request("skill", {"skill": "smat"}).replace(
                b"smat-skill", b"skill"
            )
        if set(names) - {"skill", "smat-submit", "smat-inspect"}:
            raise ValueError("Unexpected tool")
        if messages[-1]["role"] == "tool" and "run_id" in messages[-1]["content"]:
            self.result = json.loads(messages[-1]["content"])
            return chunks({"role": "assistant", "content": "Submitted."}, "stop")
        brief = {
            "goal": "Test decision" if len(sys.argv) == 1 else "Check previous report",
            "scope": "Local notes only",
            "constraints": "No changes",
            "approval": "never",
        }
        if len(sys.argv) > 1:
            brief["previous_run"] = sys.argv[1]
        if any("smat-submit" in str(m.get("tool_calls")) for m in messages):
            raise ValueError("Submission failed")
        return tool_request("submit", brief)


def main():
    profile = Profile(
        os.environ["SMAT_IMAGE_ID"],
        "scripted" if len(sys.argv) > 1 else "scripted-decision",
    )
    with Chat(("127.0.0.1", 0), Handler) as chat, arguments(profile) as args:
        threading.Thread(target=chat.serve_forever, daemon=True).start()
        env = {
            "HOME": "/smat-home",
            "PATH": os.environ["PATH"],
            **profile.environment(chat.server_port),
        }
        process = subprocess.run(
            [
                *args,
                "--allow-tool=smat",
                "--no-ask-user",
                "-p",
                "/smat PRIVATE_LAUNCHER_ONLY",
            ],
            env=env,
            text=True,
            check=False,
            capture_output=True,
            timeout=45,
        )
        if chat.failure:
            raise chat.failure
        if not chat.result or process.returncode:
            print(process.stderr[-500:], process.stdout[-500:], file=sys.stderr)
            raise RuntimeError("No submission")
        print(json.dumps(chat.result))


if __name__ == "__main__":
    main()
