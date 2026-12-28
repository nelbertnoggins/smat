"""Conservative per-attempt reservations under the controller's run lock."""

import json
from uuid import uuid4

from .db import event
from .gateway import OUTPUT_LIMIT

# Standard text GPT-4.1: whole micro-USD per token, without cache discounts.
# Use the full provider context window, NOT the advisory CLI prompt setting.
CONTEXT = 1_047_576


def configure(cur, run, provider, calls, tokens, cost):
    rates = (2, 8) if provider == "openai" else (0, 0)
    if tokens is None:
        tokens = calls * (CONTEXT + OUTPUT_LIMIT)
    if cost is None:
        cost = max(1, calls * (CONTEXT * rates[0] + OUTPUT_LIMIT * rates[1]))
    if any(type(n) is not int or not 0 < n < 2**63 for n in (tokens, cost)):
        raise ValueError("Require positive token and micro-USD limits")
    cur.execute(
        "INSERT INTO budgets(run_id,max_tokens,max_microusd,input_rate,output_rate) VALUES (%s,%s,%s,%s,%s)",
        (run, tokens, cost, *rates),
    )


def attempts(cur, run):
    cur.execute(
        """SELECT attempt_id,member_id,state,input_bound,output_bound,input_tokens,output_tokens
                   FROM model_attempts WHERE run_id=%s ORDER BY admitted_ms,attempt_id""",
        (run,),
    )
    return list(cur.fetchall())


def summary(cur, run, entries=None):
    cur.execute("SELECT * FROM budgets WHERE run_id=%s", (run,))
    budget = cur.fetchone()
    if not budget:
        return None  # Pre-Stage 5 exports have counts but no billing evidence.
    budget.pop("run_id")
    if entries is None:
        entries = attempts(cur, run)
    return budget | totals(budget, entries)


def totals(budget, entries):
    counts = {
        "settled_tokens": 0,
        "reserved_tokens": 0,
        "settled_microusd": 0,
        "reserved_microusd": 0,
        "uncertain": 0,
    }
    for entry in entries:
        if entry["state"] == "settled":
            kind = "settled"
            i, o = entry["input_tokens"], entry["output_tokens"]
        else:
            kind = "reserved"
            i, o = entry["input_bound"], entry["output_bound"]
            counts["uncertain"] += entry["state"] == "uncertain"
        counts[kind + "_tokens"] += i + o
        counts[kind + "_microusd"] += (
            i * budget["input_rate"] + o * budget["output_rate"]
        )
    return counts


def reserve(cur, row, member, now, output):
    run = row["run_id"]
    if row["model_calls"] >= row["max_calls"]:
        return None, "model_limit"
    b = summary(cur, run)
    if not b:
        return None, "missing_budget"
    for unit, extra in [
        ("tokens", CONTEXT + output),
        ("microusd", CONTEXT * b["input_rate"] + output * b["output_rate"]),
    ]:
        if b["reserved_" + unit] + b["settled_" + unit] + extra > b["max_" + unit]:
            return None, "budget_limit"
    key = uuid4().hex
    cur.execute(
        """INSERT INTO model_attempts(run_id,attempt_id,member_id,admitted_ms,input_bound,output_bound,state)
                   VALUES (%s,%s,%s,%s,%s,%s,'reserved')""",
        (run, key, member, now, CONTEXT, output),
    )
    cur.execute("UPDATE runs SET model_calls=model_calls+1 WHERE run_id=%s", (run,))
    return key, None


def usage(body):
    """Only accept one terminal, internally consistent provider usage chunk."""
    result = None
    for line in body.splitlines():
        if not line.startswith(b"data:"):
            continue
        data = line[5:].strip()
        if data == b"[DONE]":
            return result
        chunk = json.loads(data)
        if result is not None:
            return None
        info = chunk.get("usage")
        if info is not None:
            i, o, total = (
                info[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")
            )
            if (
                chunk.get("choices") != []
                or any(type(n) is not int or n < 0 for n in (i, o, total))
                or total != i + o
            ):
                return None
            result = i, o
    return None


def settle(cur, run, key, actual, now):
    cur.execute(
        "SELECT * FROM model_attempts WHERE run_id=%s AND attempt_id=%s FOR UPDATE",
        (run, key),
    )
    entry = cur.fetchone()
    if not entry:
        raise ValueError("Unknown model attempt")
    if entry["state"] == "settled":
        if actual and actual != (entry["input_tokens"], entry["output_tokens"]):
            raise ValueError("Conflicting usage")
        return
    if actual is not None:
        i, o = actual
        if not (0 <= i <= entry["input_bound"] and 0 <= o <= entry["output_bound"]):
            raise ValueError("Provider exceeded reservation")
        state = "settled"
    else:
        i = o = None
        state = "uncertain"
    if entry["state"] != state:
        cur.execute(
            "UPDATE model_attempts SET input_tokens=%s,output_tokens=%s,state=%s WHERE run_id=%s AND attempt_id=%s",
            (i, o, state, run, key),
        )
        event(cur, run, entry["member_id"], now, "usage", state, key)


def interrupt(cur, run):
    cur.execute(
        "UPDATE model_attempts SET state='uncertain' WHERE run_id=%s AND state='reserved'",
        (run,),
    )
