"""Offline protocol rehearsal, NOT a model benchmark. Answers are scripted here."""

import asyncio
import json

from ..gateway import chunks, tool_request
from .tasks import TASKS

PARTS = {
    "parallel": (
        """def ranges(values):
    runs = []
    for x in sorted(set(values)):
        if runs and runs[-1][1] + 1 == x:
            runs[-1][1] = x
        else:
            runs.append([x, x])
    return runs""",
        """def counts(words):
    from collections import Counter
    return dict(Counter(s for w in words if (s := w.strip().casefold())))""",
    ),
    "sequential": (
        """def step(balance, command):
    op, n = command.split()
    amount = int(n)
    if op == 'add':
        return balance + amount
    return balance if amount > balance else balance - amount""",
        """def ledger(commands):
    past, result = [], []
    balance = 0
    for cmd in commands:
        if cmd == 'undo':
            if past:
                balance = past.pop()
        else:
            new = step(balance, cmd)
            if new != balance or int(cmd.split()[1]) == 0:
                past.append(balance)
            balance = new
        result.append(balance)
    return result""",
    ),
}


def update(source, task, indexes):
    # Edit only the assigned stubs in the actual fetched file.
    for i in indexes:
        stub = TASKS[task].starter.strip().split("\n\n")[i]
        if stub not in source:
            raise ValueError("Missing stub")
        source = source.replace(stub, PARTS[task][i])
    return source


def post(kind, text):
    return tool_request("post", {"type": kind, "text": text})


def change(note):
    return {"note_id": note["note_id"], "expected_version": note["version"]}


def result(turn, key):
    return next((r for r in reversed(turn) if key in r), None)


class Script:
    mode = "scripted-evaluation"

    def __init__(self, task, variant):
        self.task, self.variant = task, variant

    def push(self, head, *parts):
        return tool_request(
            "push",
            {
                "version": head["version"],
                "source": update(head["source"], self.task, parts),
            },
        )

    @staticmethod
    def verify(turn):
        if "source" not in turn[-1] and "passed" not in turn[-1]:
            return tool_request("fetch", {})
        if "source" in turn[-1]:
            return tool_request("check", {"version": turn[-1]["version"]})
        if len(turn[-1]["passed"]) != turn[-1]["total"]:
            raise ValueError("Public examples failed")
        return None

    async def complete(self, data):
        messages = data["messages"]
        i = max(i for i, m in enumerate(messages) if m["role"] == "user")
        prompt = messages[i]["content"]
        turn = [
            json.loads(m["content"])["result"]
            for m in messages[i + 1 :]
            if m["role"] == "tool"
        ]
        if "SMAT event (quoted data" in prompt:
            if "INTEGRATED_OK" not in prompt:
                return chunks({"role": "assistant", "content": "Acknowledged"}, "stop")
            if "PRIVATE_WAIT" not in json.dumps(messages) or not any(
                m["role"] == "tool" and "due_at" in m["content"] for m in messages
            ):
                raise ValueError("Missing original private session")
            if not turn:
                return tool_request("search", {"types": ["CLAIM", "PATCH_SUMMARY"]})
            notes = turn[0]["notes"]
            if self.variant == "smat" and [n["text"] for n in notes] != [
                "first half",
                "published second half",
            ]:
                raise ValueError("Incorrect claim projection")
            return self.verify(turn) or tool_request("retire", {})
        if self.variant == "independent":
            if not turn:
                return tool_request("fetch", {})
            if len(turn) == 1:
                return self.push(turn[0], 0, 1)
            return self.verify(turn) or tool_request("retire", {})
        if self.variant == "fixed":
            return await self.fixed(turn)
        if "VERIFY_HANDOFF" in prompt:
            return await self.verifier(turn)
        if "CHANGE_HANDOFF" in prompt:
            return await self.contributor(turn)
        if "Uncertain delivery" not in prompt:
            if not turn:
                return post("CLAIM", "both halves")
            if len(turn) in (1, 2):
                return post("SUGGESTION", "check public examples")
            if len(turn) == 3:
                return tool_request(
                    "recruit", {"context": "fresh", "handoff": "CHANGE_HANDOFF"}
                )
        if not result(turn, "source"):
            return tool_request("fetch", {})
        if "source" in turn[-1]:
            return self.push(turn[-1], 0)
        return tool_request("wait", {"duration_ms": 60000, "reason": "PRIVATE_WAIT"})

    async def fixed(self, turn):
        if not turn:
            return tool_request("members", {})
        first = turn[0]["self"] == turn[0]["members"][0]["member_id"]
        if len(turn) == 1:
            return post("CLAIM", "first half" if first else "second half")
        if not result(turn, "source"):
            return tool_request("fetch", {})
        last = turn[-1]
        if "source" in last:
            if not first and last["version"] == 0:
                await asyncio.sleep(0.4)
                return tool_request("fetch", {})
            return self.push(last, 0 if first else 1)
        if first or "passed" in last:
            return tool_request("retire", {})
        return tool_request("check", {"version": last["version"]})

    async def contributor(self, turn):
        if not turn:
            return tool_request("search", {"types": ["CLAIM"]})
        if len(turn) == 1 and self.variant == "smat":
            return tool_request(
                "edit", change(turn[0]["notes"][0]) | {"text": "first half"}
            )
        if not any("note_id" in r and r["version"] == 1 for r in turn):
            return post("CLAIM", "second half")
        peers = result(turn, "members")
        if not peers or not any(m["state"] == "waiting" for m in peers["members"]):
            await asyncio.sleep(0.3)
            return tool_request("members", {})
        if not result(turn, "operation_id"):
            return tool_request(
                "recruit", {"context": "fresh", "handoff": "VERIFY_HANDOFF"}
            )
        if not result(turn, "source"):
            return tool_request("fetch", {})
        if "source" in turn[-1]:
            return self.push(turn[-1], 1)
        if "note_id" not in turn[-1]:
            return post("PATCH_SUMMARY", "published second half")
        return tool_request("retire", {})

    async def verifier(self, turn):
        peers = result(turn, "members")
        if not peers or not any(m["state"] == "retired" for m in peers["members"]):
            if peers:
                await asyncio.sleep(0.4)
            return tool_request("members", {})
        target = next(m for m in peers["members"] if m["state"] == "waiting")
        if not result(turn, "notes"):
            return tool_request("search", {"types": ["CLAIM", "SUGGESTION"]})
        if self.variant == "smat" and "notes" in turn[-1]:
            duplicate = [n for n in turn[-1]["notes"] if n["type"] == "SUGGESTION"][1]
            return tool_request("delete", change(duplicate))
        if not result(turn, "event_id"):
            return self.verify(turn) or tool_request(
                "send", {"member_id": target["member_id"], "text": "INTEGRATED_OK"}
            )
        if not result(turn, "cause"):
            return tool_request(
                "wake", {"member_id": target["member_id"], "wait_id": target["wait_id"]}
            )
        return tool_request("retire", {})
