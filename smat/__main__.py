"""Local operator interface. No management routes are exposed to members."""

import argparse
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

from .controller import Controller, Fenced
from .db import migrate
from .gateway import OpenAI, Scripted, ScriptedRetirement, ScriptedTeam, ScriptedWait
from .supervisor import DockerRuntime, FakeRuntime, supervise


def main():
    cli = argparse.ArgumentParser(prog="python -m smat", description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate")
    run = commands.add_parser("run", help="Run a bounded foreground team")
    run.add_argument("--goal", required=True)
    run.add_argument("--repo", type=Path, default=Path.cwd())
    run.add_argument("--runtime", choices=["fake", "copilot"], default="fake")
    run_provider_choices = [
        "scripted",
        "scripted-team",
        "scripted-retirement",
        "scripted-wait",
        "openai",
    ]
    run.add_argument(
        "--provider",
        choices=run_provider_choices,
        default="scripted",
    )
    run.add_argument("--seconds", type=int, default=120)
    run.add_argument("--max-calls", type=int, default=8)
    run.add_argument(
        "--max-tokens",
        type=int,
        help="Total provider tokens, including outstanding reservations",
    )
    run.add_argument(
        "--max-microusd",
        type=int,
        help="Total modeled cost in millionths of a US dollar",
    )
    run.add_argument("--initial", type=int, default=1)
    run.add_argument("--concurrent", type=int, default=1)
    run.add_argument("--cumulative", type=int, default=1)
    recovery = commands.add_parser(
        "recover", help="Reconcile an interrupted foreground run"
    )
    recovery.add_argument("run_id")
    recovery.add_argument("--repo", type=Path, default=Path.cwd())
    recovery.add_argument(
        "--provider",
        required=True,
        choices=[*run_provider_choices, "scripted-evaluation"],
    )
    for command in ["status", "events", "pause", "resume", "stop", "export"]:
        commands.add_parser(command).add_argument("run_id")
    args = cli.parse_args()
    controller = Controller()
    if args.command == "migrate":
        migrate()
        return
    if args.command in ("run", "recover"):
        recovering = args.command == "recover"
        if recovering:
            record = controller.export(args.run_id)
            if args.provider != record["provider"]:
                cli.error("Provider does not match original run")
            args.runtime = "fake" if record["runtime"] == "fake" else "copilot"
            args.initial = record["limits"]["initial_count"]
            args.concurrent = record["limits"]["concurrent_limit"]
            args.max_calls = record["max_calls"]
            args.seconds = (record["deadline_ms"] - record["created_ms"]) // 1000
        if args.provider == "openai" and args.runtime != "copilot":
            cli.error("Live inference requires --runtime copilot")
        if args.provider == "scripted-evaluation":
            from .evaluation.script import Script

            provider = Script(**record["evaluation"])
        elif args.provider == "scripted-team":
            if args.initial != 1 or args.concurrent < 3 or args.max_calls < 13:
                cli.error(
                    "scripted-team requires --initial 1, --concurrent and --cumulative ≥3 and --max-calls ≥13"
                )
            provider = ScriptedTeam()
        elif args.provider == "scripted-retirement":
            if args.initial != 1 or args.concurrent < 2 or args.max_calls < 10:
                cli.error(
                    "scripted-retirement requires --initial 1, --concurrent and --cumulative ≥2 and --max-calls ≥10"
                )
            provider = ScriptedRetirement()
        elif args.provider == "scripted-wait":
            if (
                args.initial != 1
                or args.concurrent < 2
                or args.max_calls < 10
                or args.seconds < 45
            ):
                cli.error(
                    "scripted-wait requires --initial 1, --concurrent and --cumulative ≥2, --max-calls ≥10 and --seconds ≥45"
                )
            provider = ScriptedWait()
        elif args.provider == "scripted":
            provider = Scripted()
        else:
            provider = OpenAI(os.getenv("OPENAI_API_KEY"))
        repo = args.repo.resolve()
        revision = subprocess.check_output(
            ["git", "-C", repo, "rev-parse", "--verify", "HEAD^{commit}"], text=True
        ).strip()
        runtime = (
            FakeRuntime() if args.runtime == "fake" else DockerRuntime(repo, revision)
        )
        if recovering and record["revision"] != revision:
            cli.error("Repository revision does not match original run")
        rid = (
            args.run_id
            if recovering
            else controller.create(
                args.goal,
                revision,
                runtime.name,
                provider.mode,
                seconds=args.seconds,
                max_calls=args.max_calls,
                max_tokens=args.max_tokens,
                max_microusd=args.max_microusd,
                initial=args.initial,
                concurrent=args.concurrent,
                cumulative=args.cumulative,
            )
        )
        print("run_id:", rid, file=sys.stderr, flush=True)
        data = asyncio.run(
            supervise(controller, rid, runtime, provider, recover=recovering)
        )
    else:
        if args.command in ("pause", "resume", "stop"):
            getattr(controller, args.command)(args.run_id)
        data = controller.export(args.run_id)
    if args.command == "events":
        data = data["events"]
    elif args.command not in ("export", "run", "recover"):
        data = {
            k: v
            for k, v in data.items()
            if k not in ("notes", "events", "answer", "goal", "attempts")
        }
    print(json.dumps(data, indent=2))
    if args.command in ("run", "recover") and data["stop_reason"] != "turn_complete":
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except Fenced:
        raise SystemExit("Unknown run or fenced lease") from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
