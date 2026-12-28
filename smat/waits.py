"""Wait intents and wake arbitration. All writes run under the run lock."""

import json
from dataclasses import dataclass, field
from uuid import uuid4

from pydantic import Field, ValidationError

from . import peers
from .board import Arguments, Identifier, error
from .db import event


class Wait(Arguments):
    """Suspend yourself and free compute until timeout or explicit wake. Messages alone do not wake you. Use as the last call of your turn."""

    duration_ms: int = Field(gt=0)
    reason: str | None = Field(None, max_length=2048)


class Wake(Arguments):
    """End another member's current wait early. Get its public wait_id with members. Only the first wake reason is delivered."""

    member_id: Identifier
    wait_id: Identifier
    reason: str | None = Field(None, max_length=2048)


@dataclass(frozen=True)
class Checkpoint:
    wait_id: str | None
    session_id: str
    fake_history: str | None = field(default=None, repr=False)


def begin(cur, row, member, request_id, args, now, *, busy):
    try:
        request = Wait.model_validate(args)
    except ValidationError:
        return error(
            "INVALID_REQUEST",
            "Wait is self-only and needs a positive integer duration_ms",
        )
    if busy:
        reply = error(
            "BUSY", "Wait requires a tool boundary; retry after other calls finish"
        )
        reply["error"]["retryable"] = True
        return reply
    due = now + request.duration_ms
    if due >= row["deadline_ms"]:
        return error("INVALID_REQUEST", "Wait must end before the run deadline")
    run, wid = row["run_id"], uuid4().hex
    cur.execute(
        """INSERT INTO member_waits(run_id,member_id,epoch,wait_id,request_id,reason,due_ms)
                   SELECT run_id,member_id,lease_epoch,%s,%s,%s,%s FROM members
                   WHERE run_id=%s AND member_id=%s""",
        (wid, request_id, request.reason, due, run, member),
    )
    # This fence commits with the MCP receipt, before Copilot can issue its
    # speculative follow-up request. Dispatched work ends at the boundary.
    cur.execute(
        "UPDATE members SET state='suspending',lease_hash=NULL WHERE run_id=%s AND member_id=%s",
        (run, member),
    )
    cur.execute(
        """SELECT seq,event_id,kind FROM inbox WHERE run_id=%s AND recipient=%s
                   AND completed_ms IS NULL AND batch_id IS NOT NULL""",
        (run, member),
    )
    for msg in cur.fetchall():
        cur.execute("UPDATE inbox SET completed_ms=%s WHERE seq=%s", (now, msg["seq"]))
        event(cur, run, member, now, "delivered", msg["kind"], msg["event_id"])
    return {"result": {"wait_id": wid, "due_at": due}}


def resolve(cur, run, wait, now, sender=None, reason=None):
    member, wid = wait["member_id"], wait["wait_id"]
    cause = "peer" if sender else "timeout"
    body = json.dumps({"wait_id": wid, "cause": cause, "reason": reason})
    peers.enqueue(cur, run, member, "wake", body, sender)
    # The inbox sequence orders competing pending wakes even at the same ms.
    cur.execute(
        """UPDATE member_waits SET wake_seq=%s,cause=%s WHERE run_id=%s AND wait_id=%s AND wake_seq IS NULL""",
        (cur.lastrowid, cause, run, wid),
    )
    if cur.rowcount != 1:
        raise RuntimeError("Wait already resolved")
    cur.execute(
        "UPDATE members SET state='wake_pending' WHERE run_id=%s AND member_id=%s AND state='waiting'",
        (run, member),
    )
    event(cur, run, member, now, "wake_cause", cause, wid)
    return cause


def due(cur, run, now):
    cur.execute(
        """SELECT member_id,wait_id FROM member_waits
                   WHERE run_id=%s AND wake_seq IS NULL AND failure IS NULL AND due_ms<=%s
                   ORDER BY due_ms,member_id""",
        (run, now),
    )
    for wait in cur.fetchall():
        resolve(cur, run, wait, now)


def wake(cur, run, caller, args, now):
    try:
        request = Wake.model_validate(args)
    except ValidationError:
        return error("INVALID_REQUEST", "Supply a member_id and wait_id")
    cur.execute(
        """SELECT w.*,m.state FROM members m LEFT JOIN member_waits w USING(run_id,member_id)
                   WHERE m.run_id=%s AND m.member_id=%s ORDER BY w.epoch DESC LIMIT 1""",
        (run, request.member_id),
    )
    wait = cur.fetchone()
    if (
        not wait
        or caller == request.member_id
        or not wait["wait_id"]
        or wait["state"] in ("retired", "retiring", "failed")
    ):
        return error("NOT_WAITING", "No such waiting peer")
    if wait["wait_id"] != request.wait_id:
        return error("STALE_WAIT", "This is not the current wait")
    cause = wait["cause"] or resolve(cur, run, wait, now, caller, request.reason)
    return {"result": {"wait_id": request.wait_id, "cause": cause}}


def next_resume(cur, run):
    # Queued wakes count against recruitment, not against available resume
    # permits. Already admitted provisioning and stopping workers hold theirs.
    cur.execute(
        """SELECT m.member_id,m.lease_epoch,m.session_id,w.wait_id,w.fake_history
                   FROM members m JOIN member_waits w ON w.run_id=m.run_id AND w.member_id=m.member_id AND w.epoch=m.lease_epoch
                   WHERE m.run_id=%s AND m.state='wake_pending'
                   ORDER BY w.wake_seq LIMIT 1""",
        (run,),
    )
    member = cur.fetchone()
    if not member:
        return None
    cur.execute(
        """SELECT concurrent_limit > (SELECT COUNT(*) FROM members WHERE run_id=%s
                   AND state IN ('provisioning','active','suspending','resuming','restoring','retiring')) AS available
                   FROM team_limits WHERE run_id=%s""",
        (run, run),
    )
    return member if cur.fetchone()["available"] else None
