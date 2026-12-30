"""Explicit task brief, peer-reported checks and run-serialized operator decisions."""

from typing import Literal
from uuid import uuid4

from pydantic import Field, field_validator

from .board import Arguments, Identifier, error
from .db import event, transaction


class Brief(Arguments):
    scope: str = Field(min_length=1, max_length=2048)
    constraints: str = Field(min_length=1, max_length=2048)
    approval: Literal["never", "manual"]

    @field_validator("scope", "constraints")
    @classmethod
    def not_blank(cls, value):
        if not value.strip():
            raise ValueError("Specify scope and constraints")
        return value


class Submit(Brief):
    """Submit only the explicit goal and boundaries. Optional previous_run starts a new team on a stopped task."""

    goal: str = Field(min_length=1, max_length=8192, pattern=r"\S")
    previous_run: Identifier | None = None
    approval: Literal["never"]


class Inspect(Arguments):
    """Read the public outcome of a run by ID, not the private peer sessions."""

    run_id: Identifier


class Report(Arguments):
    """Report a check and result, or ask a blocking operator question then end your turn. Don't retire or wait for a reply."""

    category: Literal["question", "verification"]
    text: str = Field(min_length=1, max_length=2048)


def attach(cur, run, brief):
    cur.execute(
        "INSERT INTO operator_briefs VALUES (%s,%s,%s,%s)",
        (run, brief.scope, brief.constraints, brief.approval),
    )


def brief(cur, run):
    cur.execute(
        "SELECT scope,constraints_text AS constraints,approval FROM operator_briefs WHERE run_id=%s",
        (run,),
    )
    return cur.fetchone()


def report(cur, run, member, req):
    if not req.text.strip():
        return error("INVALID_REQUEST", "Specify the question or verification result")
    cur.execute("SELECT COUNT(*) AS n FROM operator_reports WHERE run_id=%s", (run,))
    if cur.fetchone()["n"] >= 64:
        return error("LIMIT", "Report limit reached")
    key = uuid4().hex
    cur.execute(
        "INSERT INTO operator_reports(run_id,report_id,member_id,category,content) VALUES (%s,%s,%s,%s,%s)",
        (run, key, member, req.category, req.text),
    )
    return {
        "result": {"report_id": key, "decision_required": req.category == "question"}
    }


def pending(cur, run):
    cur.execute(
        """SELECT m.state FROM operator_reports r JOIN members m USING(run_id,member_id)
        WHERE r.run_id=%s AND r.category='question' AND r.answer_event IS NULL""",
        (run,),
    )
    return [r["state"] for r in cur.fetchall()]


def describe(cur, run):
    cur.execute(
        """SELECT report_id,member_id,category,content AS text,answer_event
        FROM operator_reports WHERE run_id=%s ORDER BY report_id""",
        (run,),
    )
    return list(cur.fetchall())


def steer(controller, run, text, question=None):
    """Answer once, or send non-authorizing direction to the current team."""
    from .controller import lock
    from .peers import enqueue

    if not text.strip() or len(text) > 2048:
        raise ValueError("Supply 1–2048 characters of guidance")
    with transaction() as cur:
        row = lock(cur, run)
        now = controller.clock()
        if (
            row["state"] not in ("running", "paused")
            or now >= row["deadline_ms"]
            or not row["runtime"].startswith("process:")
        ):
            raise ValueError("Steer a current process run before its deadline")
        cur.execute(
            """SELECT member_id FROM members WHERE run_id=%s AND state NOT IN
            ('retired','retiring','failed','stopped','stopping')""",
            (run,),
        )
        recipients = {m["member_id"] for m in cur.fetchall()}
        if question is not None:
            cur.execute(
                """SELECT member_id,content FROM operator_reports WHERE run_id=%s AND report_id=%s AND category='question' AND answer_event IS NULL""",
                (run, question),
            )
            ask = cur.fetchone()
            if not ask:
                raise ValueError("Unknown or already answered question")
            recipients &= {ask["member_id"]}
            text = "Question: " + ask["content"] + "\nDecision: " + text
        if not recipients:
            raise ValueError("No eligible recipient; continue the stopped task instead")
        for member in recipients:
            key = enqueue(cur, run, member, "operator", text)
            if question is not None:
                cur.execute(
                    "UPDATE operator_reports SET answer_event=%s WHERE run_id=%s AND report_id=%s",
                    (key, run, question),
                )
            event(
                cur, run, member, now, "answer" if question else "steer", "queued", key
            )
    return {"run_id": run, "queued": len(recipients)}


def summary(record):
    task = record.get("task")
    if not task:
        raise ValueError("Expected a process task")
    questions = [
        r
        for r in task["reports"]
        if r["category"] == "question" and not r["answer_event"]
    ]
    result = {
        k: record[k]
        for k in ("run_id", "state", "deadline_ms", "stop_reason", "provider", "model")
    }
    result.update(
        {
            k: task[k]
            for k in (
                "task_id",
                "previous_run",
                "access",
                "brief",
                "artifacts",
                "integrated",
            )
        }
    )
    result.update(
        outcome="decision_required"
        if questions
        else record["stop_reason"] or record["state"],
        questions=questions,
        peer_verification=[
            r["text"] for r in task["reports"] if r["category"] == "verification"
        ],
        published_urls=[
            a["url"]
            for a in task.get("github_actions", [])
            if a["state"] == "confirmed"
        ],
        pending_publication=[
            a["operation"]
            for a in task.get("github_actions", [])
            if a["state"] == "uncertain"
        ],
        members=[{k: m[k] for k in ("member_id", "state")} for m in record["members"]],
        events=len(record["events"]),
    )
    return result
