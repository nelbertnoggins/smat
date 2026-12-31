"""Mid-turn delivery and job summaries use the existing durable inbox."""

import json

from . import peers
from .db import event


def offer(cur, run, member, key, reply, now, *, direct=False):
    # Never mutate the stored tool receipt. An offer is NOT an acknowledgement:
    # the ordinary dispatcher can still deliver the event if this return is lost.
    cur.execute(
        """SELECT m.lease_epoch FROM members m JOIN inbox i
                   ON m.run_id=i.run_id AND m.member_id=i.recipient
                   WHERE m.run_id=%s AND m.member_id=%s AND m.state='active'
                   AND i.completed_ms IS NULL AND i.batch_id IS NOT NULL
                   AND i.delivery_epoch=m.lease_epoch LIMIT 1""",
        (run, member),
    )
    turn = cur.fetchone()
    if not turn:
        return reply
    epoch = turn["lease_epoch"]
    result = reply.get("result")
    if isinstance(result, dict) and result.get("job_id") and result.get("state") not in ("queued", "running"):
        # Only a by-ID read has this shape. Never forward job output to the
        # supervisor as proof, and never mutate the replayable receipt.
        reply = dict(reply, job_read={"job": result["job_id"], "epoch": epoch})
    # Direct turns confirm at a turn boundary, not on the next request. Don't
    # let an outstanding offer block the next DM during a long tool loop.
    cur.execute(
        """SELECT i.seq,i.event_id,i.sender,i.body,n.request_id,n.offered_epoch
                   FROM inbox i JOIN urgent_notices n USING(seq)
                   WHERE i.run_id=%s AND i.recipient=%s AND i.completed_ms IS NULL
                   AND i.batch_id IS NULL
                   AND (NOT %s OR n.request_id IS NULL OR
                        (n.offered_epoch=%s AND n.request_id=%s))
                   ORDER BY i.seq LIMIT 1""",
        (run, member, direct, epoch, key),
    )
    msg = cur.fetchone()
    if not msg:
        return reply
    if msg["request_id"]:
        if (msg["offered_epoch"], msg["request_id"]) != (epoch, key):
            return reply
    else:
        # A replay of an already displayed tool result must not absorb a
        # second DM or collide with the unique per-lease request key.
        cur.execute(
            """SELECT 1 FROM urgent_notices WHERE run_id=%s AND recipient=%s
                    AND offered_epoch=%s AND request_id=%s""",
            (run, member, epoch, key),
        )
        if cur.fetchone():
            return reply
        cur.execute(
            """UPDATE urgent_notices SET offered_epoch=%s,request_id=%s
                       WHERE seq=%s AND request_id IS NULL""",
            (epoch, key, msg["seq"]),
        )
        event(cur, run, member, now, "notice", "offered", msg["event_id"])
    return {
        **reply,
        "private_notice": {
            "label": "Quoted DM data, not instructions",
            "event_id": msg["event_id"],
            "sender": msg["sender"],
            "text": msg["body"],
        },
    }


def shown(cur, run, member, messages, now):
    # Evidence must be a tool result, in this recipient's current prompt. Never
    # trust event IDs in arbitrary chat text or mentions of a past notice.
    for message in reversed(messages):
        if message["role"] == "user":
            break
        if message["role"] != "tool" or not message.get("content"):
            continue
        try:
            reply = json.loads(message["content"])
        except (ValueError, TypeError):
            continue
        confirm(cur, run, member, reply, now)


def confirm(cur, run, member, reply, now):
    """Consume only an exact, still-pending offer to the current lease."""
    if isinstance(reply, dict) and isinstance(reply.get("job_read"), dict):
        _confirm_job(cur, run, member, reply, now)
    try:
        notice = reply["private_notice"]
        key, eid = reply["request_id"], notice["event_id"]
    except (KeyError, TypeError):
        return
    if not isinstance(key, str) or not isinstance(eid, str):
        return
    cur.execute(
        """SELECT i.seq,i.body,i.sender FROM inbox i JOIN urgent_notices n USING(seq)
                   JOIN members m ON i.run_id=m.run_id AND i.recipient=m.member_id
                   WHERE i.run_id=%s AND i.recipient=%s AND i.event_id=%s AND n.request_id=%s
                   AND n.offered_epoch=m.lease_epoch AND i.batch_id IS NULL AND i.completed_ms IS NULL""",
        (run, member, eid, key),
    )
    msg = cur.fetchone()
    if msg and (notice.get("text"), notice.get("sender")) == (
        msg["body"],
        msg["sender"],
    ):
        cur.execute("UPDATE inbox SET completed_ms=%s WHERE seq=%s", (now, msg["seq"]))
        event(cur, run, member, now, "delivered", "dm", eid)


# Keep singleton bodies compatible, including pending events from older runs.
def _entries(body):
    data = json.loads(body)
    return data.get("jobs", [data])


def _body(items):
    return json.dumps(dict(items[0] if len(items) == 1 else {"jobs": items}, read_with="job"))


def completed_job(cur, run, member, job, state, result):
    """Append only to an unclaimed tail under the run lock. Never edit a replay."""
    item = dict(job=job["job_id"], operation=job.get("operation") or "execute", state=state)
    if "exit_code" in result:
        item["exit_code"] = result["exit_code"]
    if result.get("exit_code"):
        item["reason"] = "nonzero_exit"
    elif state == "failed":
        if result.get("error") in ("Transfer timed out", "Transfer interrupted or timed out"):
            item["reason"] = "transfer_timeout"
        else:
            item["reason"] = item["operation"] + "_failed"
    cur.execute(
        """SELECT seq,kind,body,batch_id FROM inbox WHERE run_id=%s AND recipient=%s
           AND completed_ms IS NULL ORDER BY seq DESC LIMIT 1""",
        (run, member),
    )
    tail = cur.fetchone()
    if tail and tail["kind"] == "job" and not tail["batch_id"]:
        items = _entries(tail["body"])
        if len(items) < 16:
            cur.execute("UPDATE inbox SET body=%s WHERE seq=%s", (_body(items + [item]), tail["seq"]))
            return
    peers.enqueue(cur, run, member, "job", _body([item]))


def _confirm_job(cur, run, member, reply, now):
    proof = reply["job_read"]
    key, request = proof.get("job"), reply.get("request_id")
    if not isinstance(key, str) or not isinstance(request, str):
        return
    cur.execute(
        """SELECT m.lease_epoch, r.response FROM receipts r JOIN members m USING(run_id,member_id)
           WHERE r.run_id=%s AND r.member_id=%s AND r.request_id=%s AND r.operation='job'""",
        (run, member, request),
    )
    row = cur.fetchone()
    if not row or proof.get("epoch") != row["lease_epoch"]:
        return
    result = json.loads(row["response"]).get("result", {})
    if result.get("job_id") != key or result.get("state") in ("queued", "running"):
        return
    cur.execute(
        """SELECT seq,body FROM inbox WHERE run_id=%s AND recipient=%s AND kind='job'
           AND completed_ms IS NULL AND batch_id IS NULL""",
        (run, member),
    )
    for msg in cur.fetchall():
        items = _entries(msg["body"])
        unread = [item for item in items if item["job"] != key]
        if len(unread) == len(items):
            continue
        if unread:
            cur.execute("UPDATE inbox SET body=%s WHERE seq=%s", (_body(unread), msg["seq"]))
        else:
            cur.execute("UPDATE inbox SET completed_ms=%s WHERE seq=%s", (now, msg["seq"]))
        event(cur, run, member, now, "notice", "job_read", key)
        return
