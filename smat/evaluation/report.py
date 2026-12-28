"""Operator evidence. Never score unpublished files, board text or model claims."""

import hashlib
from collections import Counter

from .grading import HIDDEN, grade
from .tasks import TASKS, git
from .workspace import history


def metrics(row):
    active = {}
    elapsed = 0
    counts = Counter()
    for e in row["events"]:
        action, outcome, member, at = (
            e[k] for k in ("action", "outcome", "member_id", "at_ms")
        )
        counts[action, outcome] += 1
        if action == "ready":
            active[member] = at
        if (action in ("wait", "retire") and outcome == "ok") or action in (
            "reconcile",
            "stop",
            "pause",
        ):
            for key in list(active) if not member else [member]:
                elapsed += at - active.pop(key, at)
    return {
        "wall_ms": row["events"][-1]["at_ms"] - row["created_ms"],
        "active_agent_ms": elapsed,
        "calls": row["model_calls"],
        "members": len(row["members"]),
        "stale_claim_hits": counts["claim_hit", "stale"],
        "claim_hits": counts["claim_hit", "current"] + counts["claim_hit", "stale"],
        "conflicts": sum(
            n
            for (_, outcome), n in counts.items()
            if outcome in ("VERSION_CONFLICT", "PUSH_CONFLICT", "REQUEST_CONFLICT")
        ),
        "failed_transitions": sum(
            n
            for (action, outcome), n in counts.items()
            if action in ("recruit", "wait", "wake", "retire", "launch", "checkpoint")
            and outcome not in ("ok", "reserved", "waiting", "wake_pending", "replay")
        ),
        "wake_causes": [w["cause"] for w in row["waits"]],
        "stop_reason": row["stop_reason"],
        "budget": row["budget"],
    }


def materialize(repo, revision, branch, commits):
    # Build Git history from only the publication log. No worker-provided
    # paths, options, config, archives or objects enter the host repository.
    parent = revision
    readme = git(repo, "rev-parse", revision + ":README.md")
    for commit in commits:
        blob = git(repo, "hash-object", "-w", "--stdin", data=commit["source"])
        tree = git(
            repo,
            "mktree",
            data=f"100644 blob {readme}\tREADME.md\n100644 blob {blob}\tsolution.py\n",
        )
        parent = git(
            repo,
            "commit-tree",
            tree,
            "-p",
            parent,
            "-m",
            f"feat: publish version {commit['version']} by {commit['author']}",
        )
    git(repo, "update-ref", "refs/heads/" + branch, parent, "0" * 40)
    return parent


def scores(artifacts, independent):
    # The first attempt is preselected, not the best after seeing hidden tests.
    return {
        "integrated_passes": len(artifacts[0]["passed"]),
        "independent_union_passes": len(set().union(*(a["passed"] for a in artifacts)))
        if independent
        else None,
    }


async def report(row, repo, image):
    config = row["evaluation"]
    task = config["task"]
    independent = config["variant"] == "independent"
    branches = (
        [m["member_id"] for m in row["members"]] if independent else ["integration"]
    )
    artifacts = []
    for branch in branches:
        commits = history(row["run_id"], branch)
        source = commits[-1]["source"] if commits else TASKS[task].starter
        head = materialize(repo, row["revision"], branch, commits)
        passed = await grade(image, source, HIDDEN[task])
        artifacts.append(
            {
                "branch": branch,
                "commit": head,
                "source_sha256": hashlib.sha256(source.encode()).hexdigest(),
                "pushes": len(commits),
                "passed": passed,
            }
        )
    return {
        **config,
        "run_id": row["run_id"],
        "revision": row["revision"],
        "runtime": row["runtime"],
        "provider": row["provider"],
        "model": row["model"],
        "prompt_limit": row["prompt_limit"],
        "output_limit": row["output_limit"],
        "limits": row["limits"]
        | {
            "calls": row["max_calls"],
            "wall_ms": row["deadline_ms"] - row["created_ms"],
        },
        "artifacts": artifacts,
        "hidden_total": len(HIDDEN[task]),
        **scores(artifacts, independent),
        **metrics(row),
    }
