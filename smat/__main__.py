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
from .acquisition import Acquisition, Tooling
from .controller import Controller, Fenced
from .db import migrate
from .defaults import Defaults
from .direct import EFFORTS, LOGIN, Profile, is_process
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
        "run", help="Run a foreground team without launcher defaults"
    )
    launch = commands.add_parser(
        "start",
        aliases=["continue"],
        help="Start or continue a detached task",
        description="Describe the task in one argument. Flags override /smat-home/config.toml for this launch.",
    )
    launch.add_argument("--provider", choices=["scripted", "scripted-decision", LOGIN])
    launch.set_defaults(repo=None, max_calls=None, max_tokens=None, max_microusd=None)
    run.set_defaults(approval=None)
    for cmd in ("summary", "follow", "steer"):
        sub = commands.add_parser(cmd)
        sub.add_argument("run_id")
        if cmd == "steer":
            sub.add_argument("--text", required=True)
            sub.add_argument("--question")
    commands.add_parser(
        "purge-tools", help="Expire all task tooling using the latest stopped run ID"
    ).add_argument("run_id")
    commands.add_parser("list", help="Most recent task run IDs")
    chat = commands.add_parser(
        "chat", help="Start an interactive Copilot launcher with /smat"
    )
    for cmd in (launch, chat):
        cmd.add_argument(
            "--approval",
            choices=["never", "manual"],
            help="Allow separate manual publication proposals (default: never)",
        )
    for cmd in (run, launch):
        cmd.add_argument(
            "--experimental-bridge", metavar="NETWORK_ID",
            help="Grant external access to isolated commands on this exact trial bridge; no mediated tools",
        )
    for cmd in (run, launch, chat):
        cmd.add_argument(
            "--access",
            choices=["review", "edit"],
            help="Override repository access; edit permits local commits only",
        )
        cmd.add_argument(
            "--layout",
            choices=["shared", "mine"],
            help="Default draft; peers may use both",
        )
        cmd.add_argument(
            "--execution",
            choices=["none", "isolated"],
            help="Allow disposable command containers (offline by default)",
        )
        cmd.add_argument(
            "--network",
            choices=["offline", "public"],
            help="Permit credential-free public HTTPS lookup; never connects shells",
        )
        cmd.add_argument(
            "--tooling",
            type=Tooling.model_validate_json,
            metavar="JSON",
            help="Replace tool grants: acquire (outbound HTTPS), install, reuse; default all false",
        )
        cmd.add_argument(
            "--acquisition",
            type=Acquisition.model_validate_json,
            metavar="JSON",
            help="Replace public destination filters, not permissions (see config.toml)",
        )
        cmd.add_argument(
            "--seconds",
            type=int,
            help="Wall-clock deadline in seconds (1–3600 process; 1–300 otherwise)",
        )
        cmd.add_argument("--initial", type=int, help="Number of peers to start")
        cmd.add_argument(
            "--concurrent",
            type=int,
            help="Maximum simultaneous workers, including initial peers",
        )
        cmd.add_argument(
            "--cumulative",
            type=int,
            help="Maximum total peers admitted, including retired peers",
        )

    run.set_defaults(
        initial=1, concurrent=1, cumulative=1, seconds=120, provider="scripted"
    )
    run.add_argument("--repo", type=Path)
    for cmd in (run, launch):
        cmd.add_argument(
            "description",
            metavar="TASK",
            nargs="?",
            help="Describe the outcome and any instructions in one string",
        )
        cmd.add_argument("--goal", help=argparse.SUPPRESS)
        cmd.add_argument(
            "--github",
            metavar="URL",
            help="Snapshot this github.com issue or PR and fetch its pinned tree; defaults to review",
        )
        cmd.add_argument(
            "--web",
            action="append",
            default=[],
            metavar="URL",
            help="Snapshot this exact public HTTPS source (up to eight)",
        )
        cmd.add_argument(
            "--workspace",
            choices=["git", "directory", "output"],
            help="Process input type; defaults to Git or directory detection",
        )
        cmd.add_argument(
            "--allow-output",
            action="store_true",
            help="Also publish versioned reports to a non-repository /work",
        )
        cmd.add_argument(
            "--refresh-base",
            action="store_true",
            help="Fetch the updated issue base on an edit continuation without merging it",
        )
        cmd.add_argument(
            "--continue-from",
            metavar="RUN_ID",
            help="New process run from the latest stopped run of a task",
        )
    commands.add_parser(
        "review",
        help="Show a stopped repository run, local diff and proposed actions without network access",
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
    )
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
    for cmd in (run, launch, recovery, chat):
        cmd.add_argument("--model", help="Explicit Copilot subscription model")
        cmd.add_argument("--effort", choices=EFFORTS, help="Copilot reasoning effort")
    for command in ["status", "events", "pause", "resume", "stop", "export"]:
        commands.add_parser(command).add_argument("run_id")
    args = cli.parse_args()
    background = args.command in ("start", "continue")
    if background or args.command == "run":
        if (args.goal is None) == (args.description is None):
            cli.error("Supply one task description")
        if args.description is not None:
            args.goal = args.description
        if not args.goal.strip() or len(args.goal) > 8192:
            cli.error("Specify a nonblank task of at most 8192 characters")
    if background or args.command == "chat":
        settings = Defaults.load().resolve(args)
        if args.command == "chat":
            from .skill import chat

            chat(settings)
            return
        if args.command == "continue" and not args.continue_from:
            cli.error("Use --continue-from RUN_ID")
        vars(args).update(dict(settings))
        args.runtime = "process"
        args.command = "run"
        service.request("ready")
    controller = Controller()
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
    if args.command in ("review", "approve", "purge-tools"):
        from . import publication
        from .process_runtime import HOME, boundary
        from .workspaces import Task

        boundary()
        record = controller.export(args.run_id)
        task = Task.reopen(Path("/work"), HOME, record)
        if args.command == "purge-tools":
            from . import tooling

            data = tooling.reconcile(task, purge_run=args.run_id)
        elif args.command == "review":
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
            if not process or not args.model:
                cli.error("copilot-login requires process mode and an explicit model")
        elif args.model is not None or args.effort is not None:
            cli.error("Model and effort overrides require copilot-login")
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
                or args.experimental_bridge is not None
                or args.execution
                or args.layout
                or args.network
                or args.tooling
                or args.acquisition
                or args.refresh_base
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
                args.effort,
            )
            boundary()
            if repo != Path("/work"):
                cli.error("Only /work can be selected in process mode")
            if not recovering:
                from . import github, jobs, sources

                bridge = args.experimental_bridge
                if bridge is not None and (
                    not bridge
                    or args.execution != "isolated"
                    or args.network == "public"
                    or (args.tooling or Tooling()) != Tooling()
                    or args.github
                    or args.web
                    or args.approval == "manual"
                    or args.refresh_base
                ):
                    cli.error("Experimental bridge requires isolated execution, no lookup, tooling, remote inputs or publication")
                grants = {
                    "layout": args.layout or "shared",
                    "network": "bridge" if bridge else args.network or "offline",
                    "bridge": bridge,
                    "tooling": args.tooling or Tooling(),
                    "acquisition": args.acquisition or Acquisition(),
                    "runner": jobs.identify(bridge) if args.execution == "isolated" else None,
                }

                grants["tooling"].check(bool(grants["runner"]), grants["acquisition"])
                if args.refresh_base and not args.continue_from:
                    cli.error("--refresh-base requires --continue-from")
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
                from . import jobs

                jobs.check_recovery(task, record["state"])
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
                    **grants,
                )
                if args.refresh_base:
                    task = github.refresh(task)
            else:
                task = Task.new(
                    repo,
                    HOME,
                    "output" if args.github else args.workspace or "auto",
                    args.allow_output,
                    access=args.access,
                    web=web,
                    **grants,
                    remote=github.snapshot(args.github) if args.github else None,
                )
            commands = "offline" if task.runner else "disabled"
            if task.bridge:
                commands = f"EXTERNAL bridge {task.bridge}; no SMAT egress filtering"
            print(
                f"{task.tooling.describe()}; "
                f"Destination filters (not grants): {task.acquisition.model_dump_json()}; "
                f"Task: {task.kind}, {task.access}, default draft: {task.layout}; execution: {task.runner or 'none'}; lookup: {task.network == 'public'}; commands: {commands}; deadline: {args.seconds}s; peers: {args.initial}/{args.concurrent}/{args.cumulative if not recovering else record['limits']['cumulative_limit']}; workspace tools: {', '.join(sorted(task.tools))}",
                file=sys.stderr,
                flush=True,
            )
            revision = task.revision
            runtime = ProcessRuntime(repo, revision, profile, provider, task)
            runner = run_process
            print(
                f"Direct Copilot: {profile.provider}, {profile.model}; effort: {profile.effort or 'default'}; no hard inference limits",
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
                approval=args.approval,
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
                        **task.config,
                        "approval": args.approval,
                        "model": profile.model,
                        "effort": profile.effort,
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
                task = Task.reopen(Path("/work"), HOME, record)
                if task.bridge:
                    from . import jobs

                    jobs.check_recovery(task, record["state"])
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
