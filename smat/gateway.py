"""Host-only OpenAI chat-completions gateway. No provider secrets in workers."""

import json
from typing import Literal

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .board import TOOLS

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
    tools: list[dict] = Field(max_length=len(TOOLS))
    stream: Literal[True]
    stream_options: dict = Field(default_factory=dict)

    def payload(self):
        names = {
            t.get("function", {}).get("name")
            for t in self.tools
            if isinstance(t.get("function"), dict)
            and isinstance(t["function"].get("name"), str)
        }
        if names != {"smat-" + tool["name"] for tool in TOOLS} or any(
            t.get("type") != "function" for t in self.tools
        ):
            raise HTTPException(400, "Unexpected tool set")
        return self.model_dump(exclude_unset=True) | {
            "stream_options": {"include_usage": True}
        }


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
