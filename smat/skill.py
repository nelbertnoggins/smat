"""Restricted operator-chat MCP. Never expose this server to a peer."""

import json
import os
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .defaults import Defaults
from .direct import LOGIN, Profile
from .operator import Inspect, Submit
from .process_runtime import APP, boundary
from .tools import schemas
from .worker.bridge import serve_mcp

CONTRACTS = {"submit": Submit, "inspect": Inspect}


def command(params, settings):
    req = CONTRACTS[params["name"]].model_validate(params["arguments"])
    if isinstance(req, Inspect):
        return ["summary", req.run_id]
    # The model supplies no policy fields. Pin every launch setting to the
    # operator's chat, even if the defaults file changes before submission.
    args = ["start", "--goal=" + req.goal]
    options = settings.model_dump(exclude_none=True, exclude={"acquisition", "tooling"})
    args.extend(f"--{k}={v}" for k, v in options.items())
    args.append("--tooling=" + settings.tooling.model_dump_json())
    args.append("--acquisition=" + settings.acquisition.model_dump_json())
    if req.previous_run:
        args.append("--continue-from=" + req.previous_run)
    return args


def invoke(params, config):
    args = command(params, config["settings"])
    if args[0] == "start":
        if config.get("submitted"):
            return {
                "isError": True,
                "content": [
                    {
                        "type": "text",
                        "text": "One submission per chat. Inspect the existing run; do not resubmit.",
                    }
                ],
            }
        config["submitted"] = True
    env = {
        k: v
        for k, v in os.environ.items()
        if k.startswith("SMAT_DB_") or k in ("PATH", "HOME", "SMAT_IMAGE_ID")
    }
    process = subprocess.run(
        ["/usr/local/bin/smat", *args],
        check=False,
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    if process.returncode:
        raise ValueError("Check smat list before retrying")
    return {"content": [{"type": "text", "text": process.stdout}]}


@contextmanager
def arguments(settings):
    # No credentials on argv, in Copilot's environment, or in its MCP config.
    with tempfile.TemporaryDirectory() as root:
        path = Path(root) / "operator.json"
        path.write_text(
            json.dumps(
                {
                    k: v
                    for k, v in os.environ.items()
                    if k.startswith("SMAT_DB_") or k == "SMAT_IMAGE_ID"
                }
            )
        )
        server = {
            "type": "stdio",
            "env": {"HOME": "/smat-home", "PATH": "/usr/local/bin:/usr/bin:/bin"},
            "command": "/usr/local/bin/python",
            "args": [
                "-m",
                "smat.skill",
                str(path),
                settings.model_dump_json(),
            ],
            "tools": ["*"],
            "deferTools": "never",
        }
        yield [
            "copilot",
            "--no-auto-update",
            "--disable-client-telemetry",
            "--sync-session=off",
            "--disable-builtin-mcps",
            "--available-tools",
            "skill",
            "smat-submit",
            "smat-inspect",
            "--allow-tool=skill",
            "--additional-mcp-config=" + json.dumps({"mcpServers": {"smat": server}}),
        ]


def chat(settings):
    boundary()
    profile = Profile(
        os.getenv("SMAT_IMAGE_ID", ""), LOGIN, settings.model, settings.effort
    )
    if settings.provider != LOGIN or not os.isatty(0) or not os.isatty(1):
        raise ValueError(
            "Use an interactive terminal and an explicit Copilot login model"
        )
    print(
        "Copilot chat and tasks may incur charges. Selected:",
        profile.model,
        f"Task access: {settings.access}; publication: {settings.approval}; "
        f"{settings.tooling.describe()}; "
        f"Destination filters (not grants): {settings.acquisition.model_dump_json()}; "
        f"draft: {settings.layout}; execution: {settings.execution}; network: {settings.network}; {settings.seconds}s; up to {settings.cumulative} peers. Review each tool invocation.",
    )
    with tempfile.TemporaryDirectory() as temp, arguments(settings) as args:
        env = {
            "HOME": "/smat-home",
            "PATH": os.environ["PATH"],
            "TERM": os.getenv("TERM", "xterm"),
            "GH_CONFIG_DIR": temp,
            **profile.environment(),
        }
        raise SystemExit(
            subprocess.call([*args, *profile.model_args()], cwd=APP, env=env)
        )


if __name__ == "__main__":
    os.environ.update(json.loads(Path(sys.argv[1]).read_text()))
    settings = Defaults.model_validate_json(sys.argv[2])
    serve_mcp({"tools": schemas(CONTRACTS), "settings": settings}, invoke)
