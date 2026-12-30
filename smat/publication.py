"""Review local changes, then explicitly authorize one GitHub write at a time."""

import time

from .db import event, transaction
from .github import GitHub
from .sources import digest
from .workspaces import git


def review(task, record):
    """Never contact GitHub. Only expose the final tree, not intermediate commits."""
    if task.kind not in ("git", "github") or record["state"] != "stopped":
        raise ValueError("Review requires a stopped repository run")
    run = record["run_id"]
    source = (
        task.snapshots[0]
        if task.kind == "github"
        else {"url": "local", "revision": task.source, "kind": "git"}
    )
    base = source["revision"]
    tip = record["task"]["integrated"]
    if git(task.repo, "merge-base", base, tip) != base:
        raise ValueError(
            "Integrate the refreshed issue base before preparing a proposal"
        )
    flags = [
        "--no-ext-diff",
        "--no-textconv",
        "--no-color",
        "--no-renames",
        base,
        tip,
        "--",
    ]
    diff = git(task.repo, "diff", "--binary", "--full-index", *flags, raw=True)
    workbench = record["task"].get("workbench", {})
    jobs = workbench.get("jobs", [])
    runs = [j for j in jobs if j["state"] == "finished" and j["matches_integration"]]
    verification = "not run"
    if jobs:
        verification = (
            "commands recorded; inspect results"
            if runs
            else "no completed commands on final tree"
        )
    result = {
        "run_id": run,
        "target": source["url"],
        "snapshot": source,
        "integrated": tip,
        "diff": diff,
        "checks": {
            "commands": jobs,
            "tested_tree": workbench.get("integrated_tree") if runs else None,
            "repository_tests": verification,
            "diff_check": "passed"
            if git(task.repo, "diff", "--check", *flags, conflict=True) is not None
            else "failed",
        },
        "proposals": {},
    }
    result["checks"]["reports"] = [
        r["text"] for r in record["task"]["reports"] if r["category"] == "verification"
    ]
    if task.access != "edit" or not diff:
        return result
    tree = git(task.repo, "rev-parse", tip + "^{tree}")
    target = (
        "task" if task.kind == "git" else f"{source['repository']}#{source['number']}"
    )
    title = f"fix: address {target}"
    # Peers may prepare a more specific conventional title and body as a
    # local report. Never silently publish arbitrary report content.
    evidence = "No command results recorded by SMAT."
    if jobs:
        evidence = f"Verification on `{tree}`: {len(runs)} recorded command(s), {sum(j['exit_code'] != 0 for j in runs)} non-zero exit(s). See local report for coverage and limitations."
    body = f"Proposed changes for {target}. {evidence}"
    result["proposed_pr"] = {"title": title, "body": body}
    if task.kind == "git" or record["task"].get("approval") == "never":
        return result
    if len(diff.encode()) > 1024 * 1024 or "GIT binary patch" in diff:
        raise ValueError("Review this large or binary diff manually; no publication")
    commit = git(
        task.repo,
        "commit-tree",
        tree,
        "-p",
        base,
        stdin=(title + "\n").encode(),
        timestamp=record["created_ms"] // 1000,
    )
    head = "smat/" + run
    pr = {
        "head": head,
        "base": source["base"],
        "draft": True,
        "title": title,
        "body": f"{body}\n\n<!-- smat:{run}:{commit} -->",
    }
    for action in ("branch", "draft"):
        intent = {
            "run": run,
            "actor": source["actor"],
            "actor_id": source["actor_id"],
            "repository": source["repository"],
            "repository_id": source["repository_id"],
            "action": action,
            "snapshot": digest(source),
            "base": source["base"],
            "base_sha": base,
            "integrated": tip,
            "head": head,
            "commit": commit,
            "diff_sha256": digest(diff),
        }
        if action == "draft":
            intent["pr"] = pr
        result["proposals"][action] = {**intent, "approval": digest(intent)}
    return result


def reserve(intent, *, dispatch=False):
    """Commit intent before dispatch. Unknown outcomes can only be reconciled."""
    run, action = intent["run"], intent["action"]
    with transaction() as cur:
        cur.execute("SELECT state FROM runs WHERE run_id=%s FOR UPDATE", (run,))
        if cur.fetchone()["state"] != "stopped":
            raise ValueError("Team is not stopped")
        cur.execute(
            "SELECT * FROM github_actions WHERE run_id=%s AND operation=%s FOR UPDATE",
            (run, action),
        )
        if row := cur.fetchone():
            if row["approval"] != intent["approval"]:
                raise ValueError("Approval mismatch")
            return row["state"], row["url"]
        if not dispatch:
            return "unseen", None
        cur.execute("SELECT 1 FROM task_runs WHERE previous_run=%s FOR UPDATE", (run,))
        if cur.fetchone():
            raise ValueError("Not the latest task run")
        if action == "draft":
            cur.execute(
                "SELECT 1 FROM github_actions WHERE run_id=%s AND operation='branch' AND state='confirmed'",
                (run,),
            )
            if not cur.fetchone():
                raise ValueError("Confirm branch creation first")
        cur.execute(
            "INSERT INTO github_actions(run_id,operation,approval,state) VALUES (%s,%s,%s,'uncertain')",
            (run, action, intent["approval"]),
        )
        event(cur, run, None, int(time.time() * 1000), "github_" + action, "approved")
    return "new", None


def find(gh, intent):
    head = intent["head"]
    if intent["action"] == "branch":
        tip = gh.lookup(head)
        if tip is None:
            return None
        if tip != intent["commit"]:
            raise ValueError("Branch already points to another commit")
        return gh.url + "/tree/" + head
    pulls = gh.pulls(head)
    if pulls == []:
        return None
    if not isinstance(pulls, list) or len(pulls) != 1:
        raise ValueError("Ambiguous existing PR")
    item = pulls[0]
    if (
        item["head"]["repo"]
        and item["head"]["repo"]["id"] == intent["repository_id"]
        and item["head"]["ref"] == head
        and item["head"]["sha"] == intent["commit"]
        and item["base"]["ref"] == intent["base"]
        and item["base"]["repo"]["id"] == intent["repository_id"]
        and item["user"]["id"] == intent["actor_id"]
        and item["body"] == intent["pr"]["body"]
        and item["title"] == intent["pr"]["title"]
        and type(item["number"]) is int
    ):
        return gh.url + "/pull/" + str(item["number"])
    raise ValueError("Existing PR does not match approval")


def apply(task, record, action, approval, client=GitHub):
    with task.locked():
        intent = review(task, record)["proposals"].get(action)
        if not intent or intent["approval"] != approval:
            raise ValueError(
                "Publication denied: review and explicitly approve this action and revision"
            )
        gh = client(intent["repository"])
        current = gh.identity()
        if any(
            current[k] != intent[k]
            for k in ("actor", "actor_id", "repository", "repository_id", "base")
        ):
            raise ValueError("GitHub identity or repository changed")
        state, url = reserve(intent)
        if state == "unseen":
            if not current["can_push"] or gh.tip(intent["base"]) != intent["base_sha"]:
                raise ValueError("Missing push permission or base moved")
            if action == "draft" and gh.lookup(intent["head"]) != intent["commit"]:
                raise ValueError("Unexpected remote head")
            if find(gh, intent):
                raise ValueError("Resource already exists; not creating another")
            state, url = reserve(intent, dispatch=True)
        if state == "confirmed":
            return {"state": state, "url": url}
        if state == "new":
            try:
                if action == "branch":
                    gh.push(task.repo, intent["head"], intent["commit"])
                else:
                    gh.draft(intent["pr"])
            except ValueError:
                # A timeout, disconnect or malformed response may hide success.
                pass
        url = find(gh, intent)
        if not url:
            raise ValueError(
                "Uncertain outcome: repeat approval for a read-only check, never automatic resubmission"
            )
        with transaction() as cur:
            cur.execute(
                "UPDATE github_actions SET state='confirmed',url=%s WHERE run_id=%s AND operation=%s AND approval=%s",
                (url, intent["run"], action, approval),
            )
            event(
                cur,
                intent["run"],
                None,
                int(time.time() * 1000),
                "github_" + action,
                "confirmed",
            )
        return {"state": "confirmed", "url": url}
