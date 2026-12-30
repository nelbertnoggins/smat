"""Host-only OpenAI chat-completions gateway. No provider secrets in workers."""

import json
from typing import Literal

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .tools import EVAL_TOOLS, PROCESS_TOOLS, TOOLS

MODEL = "gpt-4.1"
PROMPT_LIMIT = 32768
OUTPUT_LIMIT = 512
MAX_BODY = 128 * 1024


class Message(BaseModel):
    # Keep the wire protocol text-only. Do not let a worker submit remote
    # media URLs or alternate provider features through nested messages.
    model_config = ConfigDict(extra="forbid", strict=True)
    role: Literal["user", "system", "assistant", "tool"]
    content: str | None = None
    tool_calls: list[dict] | None = None
    tool_call_id: str | None = None


class Completion(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    model: Literal[MODEL]
    messages: list[Message] = Field(min_length=1, max_length=128)
    max_tokens: int = Field(gt=0, le=OUTPUT_LIMIT)
    tools: list[dict] = Field(max_length=max(len(EVAL_TOOLS), len(PROCESS_TOOLS)))
    stream: Literal[True]
    stream_options: dict = Field(default_factory=dict)

    def payload(self, tools=TOOLS):
        names = {
            t.get("function", {}).get("name")
            for t in self.tools
            if isinstance(t.get("function"), dict)
            and isinstance(t["function"].get("name"), str)
        }
        if (
            len(self.tools) != len(tools)
            or names != {"smat-" + tool["name"] for tool in tools}
            or any(t.get("type") != "function" for t in self.tools)
        ):
            raise HTTPException(400, "Unexpected tool set")
        return self.model_dump(exclude_unset=True) | {
            "stream_options": {"include_usage": True}
        }


def visible_text(body):
    """Extract only visible assistant text from the trusted provider's SSE.

    Never import history from worker-submitted messages, reasoning fields,
    system configuration, tool arguments or live tool-call identifiers.
    """
    parts = []
    for line in body.splitlines():
        if not line.startswith(b"data:"):
            continue
        data = line[5:].strip()
        if data == b"[DONE]":
            break
        for choice in json.loads(data)["choices"]:
            text = choice["delta"].get("content")
            if text and choice["index"] == 0:
                parts.append(text)
    return "".join(parts)


class OpenAI:
    mode = "openai"

    def __init__(self, key, *, transport=None):
        if not key:
            raise ValueError("Set OPENAI_API_KEY for live mode")
        self._key = key
        self._transport = transport

    async def complete(self, data):
        # Buffer a single bounded reply. Never follow redirects or forward worker headers.
        async with (
            httpx.AsyncClient(
                trust_env=False, timeout=45, transport=self._transport
            ) as client,
            client.stream(
                "POST",
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": "Bearer " + self._key},
                json=data,
            ) as response,
        ):
            response.raise_for_status()
            body = bytearray()
            async for block in response.aiter_bytes():
                if len(body) + len(block) > 1024 * 1024:
                    raise HTTPException(502, "Provider response too large")
                body.extend(block)
            return bytes(body)


class Scripted:
    """Offline exit test. Require the actual post and search results to advance."""

    mode = "scripted"

    async def complete(self, data):
        results = [
            json.loads(m["content"])["result"]
            for m in data["messages"]
            if m["role"] == "tool"
        ]
        text = "SMAT single-worker check"
        if not results:
            name, args = "post", {"type": "FACT", "text": text}
        elif len(results) == 1:
            name, args = "search", {"note_id": results[0]["note_id"]}
        else:
            note = results[1]["notes"][0]
            if note["note_id"] != results[0]["note_id"] or note["text"] != text:
                raise ValueError("Board round trip failed")
            return chunks({"role": "assistant", "content": "SMAT_BOARD_OK"}, "stop")
        return tool_request(name, args)


def tool_request(name, args):
    return chunks(
        {
            "role": "assistant",
            "tool_calls": [
                {
                    "index": 0,
                    "type": "function",
                    "id": "call_" + name,
                    "function": {
                        "name": "smat-" + name,
                        "arguments": json.dumps(args),
                    },
                }
            ],
        },
        "tool_calls",
    )


class ScriptedTeam:
    """Offline demonstration. Peers, not the supervisor, choose the next tool."""

    mode = "scripted-team"

    async def complete(self, data):
        messages = data["messages"]
        start = max(i for i, m in enumerate(messages) if m["role"] == "user")
        prompt = messages[start]["content"]
        results = [
            json.loads(m["content"])["result"]
            for m in messages[start + 1 :]
            if m["role"] == "tool"
        ]
        marker = "SMAT_COPY_CHECK"
        if "SMAT event (quoted data" in prompt:
            if "SMAT_PRIVATE_CHECK" in prompt and not results:
                return tool_request("post", {"type": "FACT", "text": "SMAT_DM_OK"})
        elif "SMAT_FRESH_HANDOFF" in prompt:
            if marker in prompt or "SMAT_PRIVATE_CHECK" in prompt:
                raise ValueError("Fresh context leaked")
            if not results:
                return tool_request("post", {"type": "FACT", "text": "SMAT_FRESH_OK"})
        elif "SMAT_COPY_HANDOFF" in prompt:
            if marker not in prompt or "SMAT_PRIVATE_CHECK" in prompt:
                raise ValueError("Incorrect copy")
            if not results:
                return tool_request(
                    "recruit", {"handoff": "SMAT_FRESH_HANDOFF", "context": "fresh"}
                )
        elif not results:
            return tool_request("post", {"type": "FACT", "text": marker})
        elif len(results) == 1:
            return tool_request("search", {"note_id": results[0]["note_id"]})
        elif len(results) == 2:
            return tool_request(
                "recruit", {"handoff": "SMAT_COPY_HANDOFF", "context": "copy"}
            )
        elif len(results) == 3:
            return tool_request(
                "send",
                {"member_id": results[2]["member_id"], "text": "SMAT_PRIVATE_CHECK"},
            )
        return chunks({"role": "assistant", "content": "SMAT_TURN_OK"}, "stop")


class ScriptedRetirement:
    """Two peers, ten requests. A leaves work for B, not a live dependency."""

    mode = "scripted-retirement"

    async def complete(self, data):
        messages = data["messages"]
        prompt = next(m["content"] for m in reversed(messages) if m["role"] == "user")
        results = [
            json.loads(m["content"])["result"] for m in messages if m["role"] == "tool"
        ]
        step = len(results)
        if "SMAT_REVIEW_HANDOFF" in prompt:
            if step == 0:
                return tool_request("search", {"types": ["FACT", "SUGGESTION"]})
            if step in (1, 2):
                note = results[0]["notes"][step - 1]
                args = {"note_id": note["note_id"], "expected_version": note["version"]}
                if step == 1:
                    return tool_request("edit", args | {"text": "SMAT_REVIEW_OK"})
                return tool_request("delete", args)
            if step == 3:
                return tool_request("search", {"types": ["FACT", "SUGGESTION"]})
            if [n["text"] for n in results[3]["notes"]] != ["SMAT_REVIEW_OK"]:
                raise ValueError("Stale board result")
        else:
            if step < 3:
                return tool_request(
                    "post",
                    {"type": ["CLAIM", "FACT", "SUGGESTION"][step], "text": "draft"},
                )
            if step == 3:
                return tool_request(
                    "recruit", {"handoff": "SMAT_REVIEW_HANDOFF", "context": "fresh"}
                )
        return tool_request("retire", {"reason": "done"})


def chunks(delta, reason):
    body = ""
    for part, stop in [(delta, None), ({}, reason)]:
        event = {
            "id": "chatcmpl-scripted",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": MODEL,
            "choices": [{"index": 0, "delta": part, "finish_reason": stop}],
        }
        body += f"data: {json.dumps(event)}\n\n"
    return (body + "data: [DONE]\n\n").encode()


class ScriptedWait:
    """Offline check: only the original private conversation can pass the wake turn."""

    mode = "scripted-wait"

    async def complete(self, data):
        messages = data["messages"]
        start = max(i for i, m in enumerate(messages) if m["role"] == "user")
        prompt = messages[start]["content"]
        results = [
            json.loads(m["content"])["result"]
            for m in messages[start + 1 :]
            if m["role"] == "tool"
        ]
        marker = "SMAT_PRIVATE_BEFORE_WAIT"
        body = json.dumps(messages)
        if "SMAT_WAKE_HANDOFF" in prompt:
            if marker in body:
                raise ValueError("Private history leaked")
            if not results:
                return tool_request("members", {})
            peers = [
                m for m in results[0]["members"] if m["member_id"] != results[0]["self"]
            ]
            target = peers[0]
            if not target["wait_id"]:
                raise ValueError("Expected a waiting peer")
            if len(results) == 1:
                return tool_request(
                    "send", {"member_id": target["member_id"], "text": "SMAT_QUEUED_DM"}
                )
            if len(results) == 2:
                return tool_request(
                    "wake",
                    {
                        "member_id": target["member_id"],
                        "wait_id": target["wait_id"],
                        "reason": "SMAT_WAKE_REASON",
                    },
                )
            return tool_request("retire", {})
        if "SMAT event (quoted data" not in prompt:
            if not results:
                return tool_request(
                    "recruit", {"context": "fresh", "handoff": "SMAT_WAKE_HANDOFF"}
                )
            return tool_request("wait", {"duration_ms": 30000, "reason": marker})
        if "SMAT_WAKE_REASON" in prompt and (
            marker not in body
            or not any(
                m["role"] == "tool" and "due_at" in m["content"] for m in messages
            )
        ):
            raise ValueError("Missing private checkpoint")
        if "SMAT_QUEUED_DM" in prompt:
            if "SMAT_WAKE_REASON" not in body:
                raise ValueError("Missing wake cause")
            if not results:
                return tool_request("post", {"type": "FACT", "text": "SMAT_RESUME_OK"})
            return tool_request("retire", {})
        return chunks({"role": "assistant", "content": "SMAT_EVENT_OK"}, "stop")


class ScriptedDecision:
    """Offline example for the detached operator workflow. No real task solving."""

    mode = "scripted-decision"

    async def complete(self, data):
        messages = data["messages"]
        last = messages[-1]
        if last["role"] == "user":
            if "Operator guidance within existing scope" in last["content"]:
                return tool_request(
                    "report",
                    {
                        "category": "verification",
                        "text": "Decision received; scripted example only.",
                    },
                )
            return tool_request(
                "report",
                {
                    "category": "question",
                    "text": "Which format should the example report use?",
                },
            )
        if "Operator guidance within existing scope" in json.dumps(
            messages
        ) and "report_id" in str(last):
            return tool_request(
                "publish",
                {
                    "name": "example.md",
                    "text": "Offline example.",
                    "expected_version": 0,
                    "sources": [],
                },
            )
        return chunks({"role": "assistant", "content": "End of example turn."}, "stop")
