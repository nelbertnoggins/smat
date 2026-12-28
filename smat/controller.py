"""Stage 1: one admitted identity, one short-lived execution lease per run."""

import hashlib
import json
import secrets
import time
from dataclasses import dataclass, field
from uuid import uuid4

from . import board
from .db import transaction
from .gateway import MODEL, OUTPUT_LIMIT, PROMPT_LIMIT


class Fenced(Exception):
    pass


class Limit(Exception):
    pass


@dataclass(frozen=True)
class Launch:
    run: str
    member: str
    epoch: int
    token: str = field(repr=False)


def digest(value):
    return hashlib.sha256(value.encode()).digest()


def event(cur, run, member, now, action, outcome, request=None):
    cur.execute(
        """INSERT INTO events(run_id,member_id,at_ms,action,outcome,request_id)
                   VALUES (%s,%s,%s,%s,%s,%s)""",
        (run, member, now, action, outcome, request),
    )


def lock(cur, run):
    cur.execute("SELECT * FROM runs WHERE run_id=%s FOR UPDATE", (run,))
    row = cur.fetchone()
    if not row:
        raise Fenced()
    return row


class Controller:
    def __init__(self, clock=lambda: time.time_ns() // 1_000_000):
        self.clock = clock

    def create(self, goal, revision, runtime, provider, *, seconds=120, max_calls=8):
        if (
            not goal.strip()
            or len(goal) > 8192
            or not 1 <= seconds <= 300
            or not 1 <= max_calls <= 100
        ):
            raise ValueError(
                "Require goal (1–8192 chars), seconds (1–300), max_calls (1–100)"
            )
        now = self.clock()
        run, member = uuid4().hex, uuid4().hex
        with transaction() as cur:
            cur.execute(
                """INSERT INTO runs(run_id,goal,revision,runtime,provider,model,prompt_limit,output_limit,state,created_ms,deadline_ms,max_calls)
                           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'running',%s,%s,%s)""",
                (
                    run,
                    goal,
                    revision,
                    runtime,
                    provider,
                    MODEL,
                    PROMPT_LIMIT,
                    OUTPUT_LIMIT,
                    now,
                    now + seconds * 1000,
                    max_calls,
                ),
            )
            cur.execute(
                "INSERT INTO members(run_id,member_id,state) VALUES (%s,%s,'provisioning')",
                (run, member),
            )
            event(cur, run, member, now, "create", "provisioning")
        return run

    def launch(self, run):
        with transaction() as cur:
            row = lock(cur, run)
            now = self.clock()
            if row["state"] != "running" or row["deadline_ms"] <= now:
                raise Fenced()
            cur.execute(
                "SELECT * FROM members WHERE run_id=%s AND state='provisioning' AND lease_hash IS NULL FOR UPDATE",
                (run,),
            )
            member = cur.fetchone()
            if not member:
                raise Fenced()
            epoch = member["lease_epoch"] + 1
            lease = Launch(
                run,
                member["member_id"],
                epoch,
                f"{epoch}.{secrets.token_hex(32)}",
            )
            cur.execute(
                """UPDATE members SET lease_hash=%s,lease_epoch=%s,expires_ms=%s
                           WHERE run_id=%s AND member_id=%s""",
                (
                    digest(lease.token),
                    lease.epoch,
                    row["deadline_ms"],
                    run,
                    lease.member,
                ),
            )
            event(cur, run, lease.member, now, "launch", "reserved")
            return lease

    def ready(self, lease, container_id, session_id):
        with transaction() as cur:
            row = lock(cur, lease.run)
            now = self.clock()
            if row["state"] != "running" or row["deadline_ms"] <= now:
                raise Fenced()
            cur.execute(
                """UPDATE members SET state='active',container_id=%s,session_id=%s
                           WHERE run_id=%s AND member_id=%s AND lease_epoch=%s AND lease_hash=%s
                           AND state='provisioning' AND expires_ms>%s""",
                (
                    container_id,
                    session_id,
                    lease.run,
                    lease.member,
                    lease.epoch,
                    digest(lease.token),
                    now,
                ),
            )
            if cur.rowcount != 1:
                raise Fenced()
            event(cur, lease.run, lease.member, now, "ready", "active")

    def authorize(self, cur, run, token):
        row = lock(cur, run)
        cur.execute(
            "SELECT * FROM members WHERE run_id=%s AND lease_hash=%s FOR UPDATE",
            (run, digest(token)),
        )
        member = cur.fetchone()
        now = self.clock()
        if (
            not member
            or not token.startswith(f"{member['lease_epoch']}.")
            or member["state"] != "active"
            or row["state"] != "running"
            or min(row["deadline_ms"], member["expires_ms"]) <= now
        ):
            raise Fenced()
        return row, member["member_id"], now

    def tool(self, run, token, name, request_id, args):
        with transaction() as cur:
            _, member, now = self.authorize(cur, run, token)
            key = (run, member, request_id)
            signature = digest(json.dumps(args, sort_keys=True, separators=(",", ":")))
            cur.execute(
                "SELECT * FROM receipts WHERE run_id=%s AND member_id=%s AND request_id=%s",
                key,
            )
            if receipt := cur.fetchone():
                if receipt["operation"] != name or receipt["args_hash"] != signature:
                    reply = board.error("REQUEST_CONFLICT", "Request ID already used")
                else:
                    event(cur, run, member, now, name, "replay", request_id)
                    return json.loads(receipt["response"])
            elif name == "post":
                reply = board.post(cur, run, member, args, now)
                reply["request_id"] = request_id
                cur.execute(
                    """INSERT INTO receipts(run_id,member_id,request_id,operation,args_hash,response)
                               VALUES (%s,%s,%s,%s,%s,%s)""",
                    (*key, name, signature, json.dumps(reply)),
                )
            elif name == "search":
                reply = board.search(cur, run, args)
            else:
                raise ValueError("Unknown tool")
            event(
                cur,
                run,
                member,
                now,
                name,
                reply.get("error", {}).get("code", "ok"),
                request_id,
            )
            return dict(reply, request_id=request_id)

    def admit_model(self, run, token, provider):
        # Charge attempts, including failures. Never retry outside this gate.
        with transaction() as cur:
            row, member, now = self.authorize(cur, run, token)
            if row["provider"] != provider:
                raise Fenced()
            allowed = row["model_calls"] < row["max_calls"]
            if allowed:
                cur.execute(
                    "UPDATE runs SET model_calls=model_calls+1 WHERE run_id=%s", (run,)
                )
            event(cur, run, member, now, "model", "accepted" if allowed else "limit")
            if not allowed:
                self._fence(cur, run, now, "model_limit", None)
        if not allowed:
            raise Limit()

    def stop(self, run, reason="operator", answer=None):
        """Fence immediately. The supervisor confirms removal in a separate commit."""
        with transaction() as cur:
            row = lock(cur, run)
            if row["state"] != "running":
                return
            now = self.clock()
            if now >= row["deadline_ms"]:
                reason, answer = "deadline", None
            self._fence(cur, run, now, reason, answer)

    @staticmethod
    def _fence(cur, run, now, reason, answer):
        cur.execute(
            "UPDATE runs SET state='stopping',stop_reason=%s,answer=%s WHERE run_id=%s",
            (reason, answer, run),
        )
        cur.execute(
            "UPDATE members SET state='stopping',lease_hash=NULL WHERE run_id=%s",
            (run,),
        )
        board.close_claims(cur, run, now)
        event(cur, run, None, now, "stop", reason)

    def stopped(self, run):
        with transaction() as cur:
            row = lock(cur, run)
            if row["state"] == "stopped":
                return
            if row["state"] != "stopping":
                raise Fenced()
            cur.execute("UPDATE members SET state='stopped' WHERE run_id=%s", (run,))
            cur.execute("UPDATE runs SET state='stopped' WHERE run_id=%s", (run,))
            event(cur, run, None, self.clock(), "cleanup", "stopped")

    def running(self, run):
        with transaction() as cur:
            cur.execute("SELECT state,deadline_ms FROM runs WHERE run_id=%s", (run,))
            row = cur.fetchone()
            return (
                row and row["state"] == "running" and self.clock() < row["deadline_ms"]
            )

    def export(self, run):
        with transaction() as cur:
            row = lock(cur, run)
            cur.execute(
                """SELECT member_id,state,lease_epoch,expires_ms,container_id,session_id
                           FROM members WHERE run_id=%s""",
                (run,),
            )
            row["members"] = list(cur.fetchall())
            cur.execute(
                """SELECT note_id,type,author,owner,content AS text,detail,version FROM notes
                           WHERE run_id=%s AND state='visible' ORDER BY seq""",
                (run,),
            )
            row["notes"] = list(cur.fetchall())
            cur.execute(
                "SELECT member_id,at_ms,action,outcome,request_id FROM events WHERE run_id=%s ORDER BY seq",
                (run,),
            )
            row["events"] = list(cur.fetchall())
            return row
