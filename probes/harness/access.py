"""Interactive device login and read-only checks. Never start a model session."""

import argparse
import os
import subprocess
import tempfile
from pathlib import Path

PAPER = "https://arxiv.org/abs/2612.34628v1"
COPILOT = ["copilot", "--no-auto-update"]


def environment():
    if os.getuid() != 10001 or Path.home() != Path("/smat-home"):
        raise SystemExit("Run inside the application probe with its dedicated home")
    if any(
        name.startswith(("COPILOT_", "GH_TOKEN", "GITHUB_", "OPENAI_"))
        for name in os.environ
    ):
        raise SystemExit("Remove inherited account and provider overrides")
    if (Path.home() / ".copilot/providers.json").exists():
        raise SystemExit("Use a dedicated home without custom providers")
    return {
        "HOME": "/smat-home",
        "PATH": os.environ["PATH"],
        "GH_NO_UPDATE_NOTIFIER": "1",
        "COPILOT_TELEMETRY_DISABLED": "true",
    }


def access(action):
    os.umask(0o077)
    env = environment()
    if action == "paper":
        result = subprocess.run(
            [
                "curl",
                "--fail",
                "--silent",
                "--show-error",
                "--max-time",
                "30",
                "--max-filesize",
                "1048576",
                PAPER,
            ],
            env=env,
            capture_output=True,
            check=False,
        )
        if result.returncode or b"Self-Managing Agent Teams" not in result.stdout:
            raise SystemExit(
                "Unable to verify the public paper; check network and TLS access"
            )
        print("PASS public SMAT paper over HTTPS")
        return
    with tempfile.TemporaryDirectory() as empty:
        # No gh config fallback, even when both sign-ins share the same home.
        copilot = env | {"GH_CONFIG_DIR": empty}
        if action in ("copilot", "github"):
            if not os.isatty(0) or not os.isatty(1):
                raise SystemExit("Sign in privately via an interactive terminal")
            print(
                "No OS keyring: credentials may be stored unencrypted under /smat-home."
            )
            if (
                input("Allow file storage in this dedicated home? [y/N] ").lower()
                != "y"
            ):
                raise SystemExit("Sign-in cancelled")
            if action == "copilot":
                cmd, login_env = [*COPILOT, "login", "--device-code"], copilot
            else:
                cmd, login_env = (
                    [
                        "gh",
                        "auth",
                        "login",
                        "--hostname",
                        "github.com",
                        "--web",
                        "--git-protocol",
                        "https",
                    ],
                    env,
                )
            raise SystemExit(subprocess.call(cmd, env=login_env))
        checks = [
            (
                "Copilot remote session list",
                [*COPILOT, "sessions", "list", "--remote", "--limit", "1", "--json"],
                copilot,
            ),
            ("GitHub CLI", ["gh", "auth", "status", "--hostname", "github.com"], env),
        ]
        if action == "issue":
            checks = [
                (
                    "microsoft/FreeHand#734",
                    [
                        "gh",
                        "issue",
                        "view",
                        "734",
                        "-R",
                        "microsoft/FreeHand",
                        "--json",
                        "number",
                    ],
                    env,
                )
            ]
        failed = False
        for name, cmd, route in checks:
            status = subprocess.call(
                cmd,
                env=route,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            print(
                name,
                "access confirmed"
                if status == 0
                else "unverified: check sign-in, permissions and network",
            )
            failed |= status != 0
        if failed:
            raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["paper", "copilot", "github", "check", "issue"]
    )
    access(parser.parse_args().action)
