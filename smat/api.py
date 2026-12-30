"""Only member routes. Run management and exports have no worker transport."""

import re
from collections import Counter
from typing import Literal

import httpx
from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from .board import Arguments, Identifier
from .controller import Fenced, Limit
from .evaluation.workspace import CODING
from .gateway import MAX_BODY, Completion, visible_text
from .spend import usage
from .tools import CONTRACTS, EVAL_TOOLS, TOOLS, WORKSPACE


class Call(Arguments):
    request_id: Identifier
    arguments: dict


def bearer(header):
    if not header or not re.fullmatch(r"Bearer [1-9][0-9]{0,18}\.[0-9a-f]{64}", header):
        raise Fenced()
    return header[7:]


def member_api(controller, provider, *, check_examples=None):
    app = FastAPI(openapi_url=None)

    @app.exception_handler(Fenced)
    async def forbidden(request, exc):
        return JSONResponse({"error": "FENCED"}, 403)

    @app.exception_handler(Limit)
    async def limit(request, exc):
        return JSONResponse({"error": "LIMIT"}, 429)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({"error": "INVALID_REQUEST"}, 422)

    @app.middleware("http")
    async def bound_body(request: Request, call_next):
        size = request.headers.get("content-length", "")
        if not size.isdigit() or len(size) > 8 or int(size) > MAX_BODY:
            return JSONResponse({"error": "INVALID_SIZE"}, 413)
        return await call_next(request)

    # One ASGI event loop owns all worker transports. The current MCP bridge
    # serializes calls too, but a concurrent caller cannot suspend mid-tool.
    outstanding = Counter()

    @app.post("/runs/{run}/tools/{name}")
    async def tool(
        run: Identifier,
        name: Literal[*CONTRACTS, *CODING, *WORKSPACE],
        call: Call,
        authorization: str | None = Header(None),
    ):
        token = bearer(authorization)
        key = (run, token)
        outstanding[key] += 1
        try:
            reply = await run_in_threadpool(
                controller.tool,
                run,
                token,
                name,
                call.request_id,
                call.arguments,
                busy=outstanding[key] > 1,
            )
            if name == "check" and "result" in reply:
                if check_examples is None:
                    raise HTTPException(503, "No grading sandbox")
                reply["result"] = await check_examples(reply["result"])
            return reply
        finally:
            outstanding[key] -= 1
            if not outstanding[key]:
                del outstanding[key]

    @app.post("/runs/{run}/v1/chat/completions")
    async def model(
        run: Identifier, request: Completion, authorization: str | None = Header(None)
    ):
        token = bearer(authorization)
        data = request.payload(EVAL_TOOLS if check_examples else TOOLS)
        key = await run_in_threadpool(
            controller.admit_model,
            run,
            token,
            provider.mode,
            request.max_tokens,
            data["messages"],
        )
        actual = None
        try:
            body = await provider.complete(data)
            actual = usage(body) if provider.mode == "openai" else (0, 0)
            if text := visible_text(body):
                await run_in_threadpool(controller.assistant, run, token, text)
        except (
            httpx.HTTPError,
            ValueError,
            KeyError,
            IndexError,
            TypeError,
            AttributeError,
        ):
            raise HTTPException(502, "Provider failed") from None
        finally:
            await run_in_threadpool(controller.settle, run, key, actual)
        return Response(body, media_type="text/event-stream")

    return app
