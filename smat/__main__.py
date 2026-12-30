"""Local operator interface. No management routes are exposed to members."""

import argparse
import asyncio
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from . import operator, service
from .controller import Controller, Fenced
from .db import migrate
from .direct import LOGIN, Profile, is_process
from .gateway import (
    MODEL,
    OpenAI,
    Scripted,
    ScriptedRetirement,
    ScriptedTeam,
    ScriptedWait,
)
from .supervisor import DockerRuntime, FakeRuntime, supervise


def main():
    cli = argparse.ArgumentParser(prog="python -m smat", description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("migrate")
    run = commands.add_parser(
        "run",
        aliases=["start", "continue"],
        help="Run a foreground team or start/continue a detached task",
    )
    run.add_argument("--scope")
    run.add_argument("--constraints")
    run.add_argument("--approval", choices=["never", "manual"])
    for cmd in ("summary", "follow", "steer"):
        sub = commands.add_parser(cmd)
        sub.add_argument("run_id")
        if cmd == "steer":
            sub.add_argument("--text", required=True)
            sub.add_argument("--question")
    commands.add_parser("list", help="Most recent task run IDs")
    chat = commands.add_parser(
        "chat", help="Start an interactive Copilot launcher with /smat"
    )
    chat.add_argument("--model", required=True)
    chat.add_argument("--confirm-rate", required=True)

    run.add_argument("--goal", required=True)
    run.add_argument("--repo", type=Path)
    run.add_argument(
        "--github",
        metavar="URL",
        help="Snapshot this github.com issue or PR and fetch its pinned tree; defaults to review",
    )
    run.add_argument(
        "--web",
        action="append",
        default=[],
        metavar="URL",
        help="Snapshot this exact public HTTPS source (up to eight)",
    )
    run.add_argument(
        "--access",
        choices=["review", "edit"],
        help="Repository access for this run; edit permits local commits only",
    )
    commands.add_parser(
        "review",
        help="Show a stopped GitHub run, local diff and proposed actions without network access",
    ).add_argument("run_id")
    approve = commands.add_parser(
        "approve",
        help="Authorize one reviewed GitHub action or reconcile a previous attempt",
    )
    approve.add_argument("run_id")
    approve.add_argument("action", choices=["branch", "draft"])
    approve.add_argument(
        "--digest", required=True, help="Exact action digest from review"
    )
    run.add_argument(
        "--workspace",
        choices=["git", "directory", "output"],
        help="Process input type; defaults to Git or directory detection",
    )
    run.add_argument(
        "--allow-output",
        action="store_true",
        help="Also publish versioned reports to a non-repository /work",
    )
    run.add_argument(
        "--continue-from",
        metavar="RUN_ID",
        help="New process run from the latest stopped run of a task",
    )
    run.add_argument(
        "--runtime", choices=["fake", "copilot", "process"], default="fake"
    )
    run_provider_choices = [
        "scripted",
        "scripted-team",
        "scripted-decision",
        "scripted-retirement",
        "scripted-wait",
        "openai",
        LOGIN,
    ]
    run.add_argument(
        "--provider",
        choices=run_provider_choices,
        default=None,
    )
    run.add_argument("--seconds", type=int, default=120)
    run.add_argument("--max-calls", type=int)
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
    recovery.add_argument("--repo", type=Path)
    recovery.add_argument(
        "--provider",
        required=True,
        choices=[*run_provider_choices, "scripted-evaluation"],
    )
    for cmd in (run, recovery):
        cmd.add_argument("--model", help="Explicit Copilot subscription model")
        cmd.add_argument(
            "--confirm-rate",
            help="Opt in to paid inference at this exact Copilot multiplier",
        )
    for command in ["status", "events", "pause", "resume", "stop", "export"]:
        commands.add_parser(command).add_argument("run_id")
    args = cli.parse_args()
    background = args.command in ("start", "continue")
    brief = None
    if background:
        if args.command == "continue" and not args.continue_from:
            cli.error("Use --continue-from RUN_ID")
        if args.provider not in (LOGIN, "scripted", "scripted-decision"):
            cli.error("Choose --provider scripted, scripted-decision or copilot-login")
        if not args.goal.strip() or len(args.goal) > 8192:
            cli.error("Specify a nonblank goal of at most 8192 characters")
        if not all((args.scope, args.constraints, args.approval)):
            cli.error("Specify --scope, --constraints and --approval never|manual")
        try:
            brief = operator.Brief(
                scope=args.scope, constraints=args.constraints, approval=args.approval
            )
        except ValueError:
            cli.error(
                "Specify nonblank scope and constraints of at most 2048 characters each"
            )
        args.access = args.access or "review"
        args.runtime = "process"
        args.command = "run"
        service.request("ready")
    elif args.command == "run" and any((args.scope, args.constraints, args.approval)):
        cli.error("Operator briefs require start or continue")
    if args.command == "run" and not args.provider:
        args.provider = "scripted"
    controller = Controller()
    if args.command == "chat":
        from .skill import chat

        chat(
            Profile(
                os.getenv("SMAT_IMAGE_ID", ""), LOGIN, args.model, args.confirm_rate
            )
        )
        return
    if args.command == "list":
        from .db import transaction

        with transaction() as cur:
            cur.execute(
                "SELECT task_id,run_id,state,stop_reason,created_ms FROM task_runs JOIN runs USING(run_id) ORDER BY seq DESC LIMIT 30"
            )
            print(json.dumps(cur.fetchall()))
        return
    if args.command == "steer":
        print(
            json.dumps(
                operator.steer(controller, args.run_id, args.text, args.question)
            )
        )
        return
    if args.command in ("summary", "follow"):
        previous = None
        while True:
            report = operator.summary(controller.export(args.run_id))
            if report != previous:
                print(json.dumps(report), flush=True)
            if args.command != "follow" or report["state"] == "stopped":
                return
            if not service.request("alive", args.run_id):
                if controller.export(args.run_id)["state"] == "stopped":
                    continue
                raise ValueError(
                    "No attached supervisor; inspect the run and recover explicitly"
                )
            previous = report
            time.sleep(1)
    if args.command == "migrate":
        migrate()
        return
    if args.command in ("review", "approve"):
        from . import publication
        from .process_runtime import HOME, boundary
        from .workspaces import Task

        boundary()
        record = controller.export(args.run_id)
        task = Task.reopen(Path("/work"), HOME, record)
        if args.command == "review":
            data = publication.review(task, record)
        else:
            data = publication.apply(task, record, args.action, args.digest)
        print(json.dumps(data, indent=2))
        return
    if args.command in ("run", "recover"):
        recovering = args.command == "recover"
        if recovering:
            record = controller.export(args.run_id)
            if args.provider != record["provider"]:
                cli.error("Provider does not match original run")
            args.runtime = (
                "process"
                if is_process(record["runtime"])
                else ("fake" if record["runtime"] == "fake" else "copilot")
            )
            args.initial = record["limits"]["initial_count"]
            args.concurrent = record["limits"]["concurrent_limit"]
            args.max_calls = record["max_calls"]
            args.seconds = (record["deadline_ms"] - record["created_ms"]) // 1000
        process = args.runtime == "process"
        if args.provider == LOGIN:
            if not process or not args.model or not args.confirm_rate:
                cli.error(
                    "copilot-login requires process mode, --model and --confirm-rate"
                )
        elif args.model or args.confirm_rate:
            cli.error("Model and rate overrides require copilot-login")
        if not process and args.max_calls is None:
            args.max_calls = 8
        if args.provider == "openai" and args.runtime != "copilot":
            cli.error("Live inference requires --runtime copilot")
        if args.provider == LOGIN:
            from .direct import CopilotLogin

            provider = CopilotLogin()
        elif args.provider == "scripted-evaluation":
            from .evaluation.script import Script

            provider = Script(**record["evaluation"])
        elif args.provider == "scripted-decision":
            if not process:
                cli.error("scripted-decision requires process mode")
            from .gateway import ScriptedDecision

            provider = ScriptedDecision()
        elif args.provider == "scripted-team":
            if (
                args.initial != 1
                or args.concurrent < 3
                or (not process and args.max_calls < 13)
            ):
                cli.error(
                    "scripted-team requires --initial 1, --concurrent and --cumulative ≥3 and --max-calls ≥13"
                )
            provider = ScriptedTeam()
        elif args.provider == "scripted-retirement":
            if (
                args.initial != 1
                or args.concurrent < 2
                or (not process and args.max_calls < 10)
            ):
                cli.error(
                    "scripted-retirement requires --initial 1, --concurrent and --cumulative ≥2 and --max-calls ≥10"
                )
            provider = ScriptedRetirement()
        elif args.provider == "scripted-wait":
            if (
                args.initial != 1
                or args.concurrent < 2
                or (not process and args.max_calls < 10)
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
        repo = (args.repo or (Path("/work") if process else Path.cwd())).resolve()
        task = None
        if not process:
            if not recovering and (
                args.continue_from
                or args.workspace
                or args.allow_output
                or args.github
                or args.web
                or args.access
            ):
                cli.error("Task options require --runtime process")
            revision = subprocess.check_output(
                ["git", "-C", repo, "rev-parse", "--verify", "HEAD^{commit}"], text=True
            ).strip()
        runner = supervise
        if process:
            from .process_runtime import HOME, ProcessRuntime, boundary, run_process
            from .workspaces import Task

            profile = Profile(
                os.getenv("SMAT_IMAGE_ID", ""),
                args.provider,
                args.model or MODEL,
                args.confirm_rate or "",
            )
            boundary()
            if repo != Path("/work"):
                cli.error("Only /work can be selected in process mode")
            if not recovering:
                from . import github, sources

                if args.github and (
                    args.continue_from or args.workspace not in (None, "output")
                ):
                    cli.error("--github selects a new task with an output mount")
                if len(args.web) > 8:
                    cli.error("Choose at most eight --web sources")
                if args.github and args.access == "edit" and "/pull/" in args.github:
                    cli.error("Pull requests are review-only")
                web = [sources.web(url) for url in args.web]
            if recovering:
                task = Task.reopen(repo, HOME, record)
            elif args.continue_from:
                if args.workspace:
                    cli.error("A continuation keeps the task workspace")
                task = Task.reopen(
                    repo,
                    HOME,
                    controller.export(args.continue_from),
                    continuing=True,
                    output=args.allow_output,
                    access=args.access,
                    web=web,
                )
            else:
                task = Task.new(
                    repo,
                    HOME,
                    "output" if args.github else args.workspace or "auto",
                    args.allow_output,
                    access=args.access,
                    web=web,
                    remote=github.snapshot(args.github) if args.github else None,
                )
            print(
                f"Task: {task.kind}, {task.access}; workspace tools: {', '.join(sorted(task.tools))}; no peer network or shell tools",
                file=sys.stderr,
                flush=True,
            )
            revision = task.revision
            runtime = ProcessRuntime(repo, revision, profile, provider, task)
            runner = run_process
            print(
                f"Direct Copilot: {profile.provider}, {profile.model}, {profile.rate or 'offline fixture'}; no hard inference limits",
                file=sys.stderr,
                flush=True,
            )
        else:
            runtime = (
                FakeRuntime()
                if args.runtime == "fake"
                else DockerRuntime(repo, revision)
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
                model=args.model or MODEL,
                max_tokens=args.max_tokens,
                max_microusd=args.max_microusd,
                initial=args.initial,
                concurrent=args.concurrent,
                cumulative=args.cumulative,
                task=task,
                brief=brief,
            )
        )
        print("run_id:", rid, file=sys.stderr, flush=True)
        if background:
            try:
                started = service.request("start", rid, profile)
            except ValueError:
                raise ValueError(
                    f"Run {rid} persisted. Check status before recovering; do not resubmit."
                ) from None
            if not started:
                raise ValueError(
                    "Could not start supervisor; inspect the run ID before retrying"
                )
            print(
                json.dumps(
                    {
                        "task_id": task.id,
                        "run_id": rid,
                        "provider": profile.provider,
                        "access": task.access,
                        "approval": brief.approval,
                    }
                )
            )
            return
        data = asyncio.run(
            runner(controller, rid, runtime, provider, recover=recovering)
        )
    else:
        if args.command in ("pause", "resume", "stop"):
            if args.command == "resume" and (
                record := controller.export(args.run_id)
            ).get("task"):
                from .process_runtime import HOME, boundary
                from .workspaces import Task

                boundary()
                Task.reopen(Path("/work"), HOME, record)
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
        if "task" in data:
            data["task"].pop("objective", None)
    print(json.dumps(data, indent=2))
    if (
        args.command in ("run", "recover")
        and data["state"] != "paused"
        and data["stop_reason"] != "turn_complete"
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except Fenced:
        raise SystemExit("Unknown run or fenced lease") from None
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
