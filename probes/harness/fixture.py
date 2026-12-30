"""Per-process MCP channel and direct loopback completions. No SMAT gateway."""

import json
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.request import Request, urlopen
from uuid import uuid4

if __name__ == "__main__":
    import sys

    sys.path.insert(0, "/opt/smat")

from probes.copilot.probe import check
from smat.gateway import MODEL, OUTPUT_LIMIT, PROMPT_LIMIT, chunks, tool_request
from smat.tools import CONTRACTS, schemas
from smat.worker.bridge import serve_mcp

TOOLS = {name: CONTRACTS[name] for name in ("recruit", "send", "wait", "members")}
A_ID = "a" * 32
B_ID = "b" * 32


def profile(name, port):
    # A closed set: no inherited endpoint, login, API key or fallback model.
    if name != "loopback":
        raise ValueError("Unsupported probe profile")
    return {
        "COPILOT_OFFLINE": "true",
        "COPILOT_PROVIDER_TYPE": "openai",
        "COPILOT_PROVIDER_WIRE_API": "completions",
        "COPILOT_PROVIDER_BASE_URL": f"http://127.0.0.1:{port}/v1",
        "COPILOT_MODEL": MODEL,
        "COPILOT_PROVIDER_MAX_PROMPT_TOKENS": str(PROMPT_LIMIT),
        "COPILOT_PROVIDER_MAX_OUTPUT_TOKENS": str(OUTPUT_LIMIT),
    }


def invoke(params, config):
    request = Request(os.environ["PROBE_CHANNEL"], data=json.dumps(params).encode())
    with urlopen(request, timeout=5) as response:
        return {"content": [{"type": "text", "text": response.read().decode()}]}


class Channel(HTTPServer):
    def __init__(self, member):
        super().__init__(("127.0.0.1", 0), Handler)
        self.member = member
        self.secret = secrets.token_hex(32)
        self.requests = []
        self.calls = []
        self.wait = None
        self.late = 0
        self.failure = None
        threading.Thread(target=self.serve_forever, args=(0.05,), daemon=True).start()

    def tool(self, params):
        name = params["name"]
        args = TOOLS[name].model_validate(params["arguments"])
        self.calls.append((name, args))
        if name == "recruit" and self.member == "A":
            return {"member_id": B_ID}
        if name == "send" and self.member == "B" and args.member_id == A_ID:
            return {"queued": True}
        if name == "wait" and not self.wait:
            self.wait = {
                "wait_id": uuid4().hex,
                "due_at": int(time.time() * 1000) + args.duration_ms,
            }
            return self.wait
        raise RuntimeError("Unexpected tool execution")

    def complete(self, data):
        check(
            data["model"] == MODEL and data["max_tokens"] == OUTPUT_LIMIT,
            "Wrong provider profile",
        )
        names = [t["function"]["name"] for t in data["tools"]]
        check(
            sorted(names) == sorted("smat-" + name for name in TOOLS),
            "Unexpected tools: " + str(names),
        )
        check(self.secret not in json.dumps(data), "MCP channel in model context")
        messages = data["messages"]
        self.requests.append(messages)
        check(len(self.requests) <= 15, "Unexpected inference loop")
        other = "A" if self.member == "B" else "B"
        check(
            "PRIVATE_" + other not in json.dumps(messages),
            "Private context crossed sessions",
        )
        last = messages[-1]
        if last["role"] == "user":
            # Copilot prepends a current_datetime element to the input.
            prompt = last["content"].splitlines()[-1]
            if prompt == "RECRUIT PRIVATE_A":
                return tool_request(
                    "recruit", {"context": "copy", "handoff": "HANDOFF_B"}
                )
            if prompt == "SEND PRIVATE_B":
                return tool_request("send", {"member_id": A_ID, "text": "DIRECT_TO_A"})
            if prompt == "DENY":
                return tool_request("members", {})
            if prompt == "SUSPEND":
                return tool_request("wait", {"duration_ms": 30000})
        return chunks(
            {"role": "assistant", "content": "VISIBLE_" + self.member}, "stop"
        )


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        channel = self.server
        try:
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/v1/chat/completions":
                if channel.wait:
                    # Observe attempts even after the CLI has closed its socket.
                    channel.late += 1
                    # Simulate an in-flight provider call, never emit a completion.
                    time.sleep(0.25)
                    self.send_error(403)
                    return
                body = channel.complete(data)
                kind = "text/event-stream"
            elif self.path == "/" + channel.secret:
                body = json.dumps({"result": channel.tool(data)}).encode()
                kind = "application/json"
            else:
                self.send_error(404)
                return
        except ConnectionError:
            return
        except (RuntimeError, ValueError, TypeError, KeyError, IndexError) as exc:
            channel.failure = exc
            self.send_error(400)
            return
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    serve_mcp({"tools": schemas(TOOLS)}, invoke)
