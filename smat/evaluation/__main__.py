"""Run a matched evaluation matrix on real Copilot CLI workers."""

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from ..controller import Controller
from ..gateway import OpenAI
from ..supervisor import DockerRuntime, supervise
from .report import report
from .script import Script
from .tasks import TASKS, initialize
from .workspace import POLICIES


def create(controller, repo, task, variant, provider, max_microusd, image=None):
    revision = initialize(repo, TASKS[task])
    runtime = DockerRuntime(repo, revision, image=image)
    rid = controller.create(
        TASKS[task].goal,
        revision,
        runtime.name,
        provider.mode,
        initial=2 if variant in ("independent", "fixed") else 1,
        concurrent=2,
        cumulative=3,
        seconds=120,
        max_calls=64,
        max_microusd=max_microusd,
        evaluation={"task": task, "variant": variant},
    )
    return rid, runtime


async def matrix(args):
    live = OpenAI(os.getenv("OPENAI_API_KEY")) if args.provider == "openai" else None
    root = args.output.resolve()
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    controller = Controller()
    image = None
    failed = False
    with (root / "results.jsonl").open("x") as out:
        for trial in range(1, args.repeat + 1):
            for task in [args.task] if args.task else TASKS:
                for variant in [args.variant] if args.variant else POLICIES:
                    repo = root / f"{task}-{variant}-{trial}"
                    provider = live or Script(task, variant)
                    rid, rt = create(
                        controller,
                        repo,
                        task,
                        variant,
                        provider,
                        args.max_microusd,
                        image,
                    )
                    image = rt.image
                    print(repo.name, rid, file=sys.stderr, flush=True)
                    row = await supervise(controller, rid, rt, provider)
                    result = await report(row, repo, image)
                    result["trial"] = trial
                    print(json.dumps(result), file=out, flush=True)
                    print(
                        f"{repo.name}: {result['integrated_passes']}/{result['hidden_total']} in {result['wall_ms']} ms; {result['stop_reason']}",
                        flush=True,
                    )
                    failed |= row["stop_reason"] != "turn_complete" or any(
                        m["state"] == "failed" for m in row["members"]
                    )
    return failed


def main():
    parser = argparse.ArgumentParser(
        prog="python -m smat.evaluation", description=__doc__
    )
    parser.add_argument(
        "output", type=Path, help="New private directory outside the project"
    )
    parser.add_argument("--repeat", type=int, default=2)
    parser.add_argument("--task", choices=TASKS)
    parser.add_argument("--variant", choices=POLICIES)
    parser.add_argument(
        "--provider", choices=["scripted", "openai"], default="scripted"
    )
    parser.add_argument(
        "--max-microusd",
        type=int,
        help="Per run, not per matrix; mandatory for paid OpenAI",
    )
    args = parser.parse_args()
    if not 1 <= args.repeat <= 100:
        parser.error("Require 1–100 repeats")
    if args.max_microusd is not None and not 0 < args.max_microusd < 2**63:
        parser.error("Require a positive, signed 64-bit micro-USD ceiling")
    if args.provider == "openai" and not args.max_microusd:
        parser.error("Paid evaluation requires an explicit --max-microusd per run")
    if args.max_microusd is None:
        args.max_microusd = 1
    try:
        return asyncio.run(matrix(args))
    except (ValueError, FileExistsError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
