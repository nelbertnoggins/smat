"""Run-locked, fast-forward-only single-file publication and baseline policies."""

from pydantic import Field, ValidationError

from ..board import Arguments, error
from ..db import event, transaction
from .tasks import TASKS


class Fetch(Arguments):
    """Fetch the latest published solution.py and its version. Starts at version 0."""


class Push(Arguments):
    """Publish a complete solution.py based on the fetched version. Fetch and merge on conflict."""

    version: int = Field(ge=0, le=2147483647)
    source: str = Field(min_length=1, max_length=8192)


class Check(Arguments):
    """Run public examples on the current published solution.py at this version."""

    version: int = Field(ge=0, le=2147483647)


CODING = {"fetch": Fetch, "push": Push, "check": Check}
POLICIES = {
    "independent": (
        "Work alone on a private branch. No team or board access.",
        {
            "post",
            "edit",
            "delete",
            "search",
            "members",
            "send",
            "wake",
            "recruit",
            "operation",
        },
    ),
    "fixed": (
        "Two fixed peers, shared branch and mutable board. No recruitment.",
        {"recruit"},
    ),
    "append": (
        "Dynamic peers, shared branch, append-only board. Claims persist after retirement.",
        {"edit", "delete"},
    ),
    "smat": ("Dynamic peers, shared branch and mutable board.", set()),
}


def configure(cur, row, task, variant):
    if task not in TASKS or variant not in POLICIES:
        raise ValueError("Unknown task or evaluation policy")
    cur.execute(
        "INSERT INTO evaluations(run_id,task,variant) VALUES (%s,%s,%s)",
        (row["run_id"], task, variant),
    )


def policy(cur, run):
    cur.execute("SELECT task,variant FROM evaluations WHERE run_id=%s", (run,))
    return cur.fetchone()


def publish(cur, run, member, config, name, args):
    if not config:
        return error("UNAVAILABLE", "Not an evaluation run")
    try:
        req = CODING[name].model_validate(args)
    except ValidationError:
        return error("INVALID_REQUEST", "Invalid workspace arguments")
    branch = member if config["variant"] == "independent" else "integration"
    cur.execute(
        """SELECT version,source FROM submissions WHERE run_id=%s AND branch=%s
                   ORDER BY version DESC LIMIT 1""",
        (run, branch),
    )
    head = cur.fetchone() or {"version": 0, "source": TASKS[config["task"]].starter}
    if name == "fetch":
        return {"result": head}
    if req.version != head["version"]:
        return error(
            "PUSH_CONFLICT" if name == "push" else "STALE_VERSION",
            "Fetch the current version and merge",
        )
    if name == "check":
        # Private input to the host-side sandbox, not a test verdict.
        return {"result": head | {"task": config["task"]}}
    version = req.version + 1
    cur.execute(
        "INSERT INTO submissions(run_id,branch,version,author,source) VALUES (%s,%s,%s,%s,%s)",
        (run, branch, version, member, req.source),
    )
    return {"result": {"version": version}}


def history(run, branch):
    with transaction() as cur:
        cur.execute(
            "SELECT author,version,source FROM submissions WHERE run_id=%s AND branch=%s ORDER BY version",
            (run, branch),
        )
        return list(cur.fetchall())


def audit_hits(cur, run, member, notes, now):
    # Compare the actual search response with live owners and versions at retrieval.
    for note in notes:
        if note["type"] != "CLAIM":
            continue
        cur.execute(
            """SELECT 1 FROM notes n JOIN members m ON n.run_id=m.run_id AND n.owner=m.member_id
                        WHERE n.run_id=%s AND n.note_id=%s AND n.version=%s AND n.state='visible'
                        AND m.state NOT IN ('retiring','retired','failed','stopping','stopped')""",
            (run, note["note_id"], note["version"]),
        )
        event(
            cur,
            run,
            member,
            now,
            "claim_hit",
            "current" if cur.fetchone() else "stale",
            note["note_id"],
        )
