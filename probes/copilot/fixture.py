"""Worker-only test fixture: loopback model endpoint and a single MCP tool."""

import json
import os
import secrets
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.request import Request, urlopen


def mcp():
    for line in sys.stdin:
        msg = json.loads(line)
        if "id" not in msg:
            continue
        method = msg["method"]
        if method == "initialize":
            result = {
                "protocolVersion": msg["params"]["protocolVersion"],
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "smat", "version": "0.1"},
            }
        elif method == "tools/list":
            result = {
                "tools": [
                    {
                        "name": "marker",
                        "description": "Return a session probe marker",
                        "inputSchema": {"type": "object", "properties": {}},
                    }
                ]
            }
        elif method == "tools/call" and msg["params"]["name"] == "marker":
            request = Request(
                "http://127.0.0.1:8181/marker",
                data=b"",
                headers={"Authorization": "Bearer " + os.environ["PROBE_TOKEN"]},
            )
            with urlopen(request, timeout=5) as response:
                result = {
                    "content": [{"type": "text", "text": response.read().decode()}]
                }
        else:
            result = {}
        print(
            json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result}),
            flush=True,
        )


class Provider(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.path == "/marker":
            if self.headers.get("Authorization") != "Bearer " + self.server.token:
                self.send_error(403)
                return
            # Close admission before MCP returns, not after ACP observes it.
            Path("/tmp/fenced").touch()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"TOOL_RESULT_A")
            return
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        fenced = Path("/tmp/fenced").exists()
        with open("/tmp/requests.jsonl", "a") as f:
            print(
                json.dumps(
                    {
                        "fenced": fenced,
                        "request": data,
                        "token_visible": self.server.token in json.dumps(data),
                    }
                ),
                file=f,
            )
        if fenced:
            self.send_error(403, "Member is suspending")
            return
        if not 0 < data.get("max_tokens", 0) <= 512 or self.server.accepted >= 2:
            self.send_error(400, "Outside probe budget")
            return
        self.server.accepted += 1
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        tools = [t["function"]["name"] for t in data.get("tools", [])]
        messages = data["messages"]
        if (
            "START_A" in str(messages[-1])
            and messages[-1]["role"] == "user"
            and any(t.endswith("marker") for t in tools)
        ):
            name = next(t for t in tools if t.endswith("marker"))
            delta = {
                "role": "assistant",
                "tool_calls": [
                    {
                        "index": 0,
                        "type": "function",
                        "id": "call_marker",
                        "function": {"name": name, "arguments": "{}"},
                    }
                ],
            }
            reason = "tool_calls"
        else:
            delta = {"role": "assistant", "content": "PROBE_OK"}
            reason = "stop"
        for chunk, stop in [(delta, None), ({}, reason)]:
            event = {
                "id": "chatcmpl-probe",
                "object": "chat.completion.chunk",
                "created": 1,
                "model": data["model"],
                "choices": [{"index": 0, "delta": chunk, "finish_reason": stop}],
            }
            self.wfile.write(f"data: {json.dumps(event)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")


def main():
    server = HTTPServer(("127.0.0.1", 8181), Provider)
    server.token = secrets.token_hex(32)
    server.accepted = 0
    threading.Thread(target=server.serve_forever, daemon=True).start()
    config = {
        "mcpServers": {
            "smat": {
                "type": "stdio",
                "command": "python",
                "args": ["/opt/fixture.py", "mcp"],
                "env": {"PROBE_TOKEN": server.token},
                "tools": ["*"],
                "deferTools": "never",
            }
        }
    }
    return subprocess.call(
        [
            "/opt/package/copilot",
            "--acp",
            "--stdio",
            "--no-auto-update",
            "--disable-builtin-mcps",
            "--no-ask-user",
            "--no-custom-instructions",
            "--available-tools=smat-marker",
            "--allow-tool=smat",
            "--additional-mcp-config=" + json.dumps(config),
        ]
    )


if __name__ == "__main__":
    if sys.argv[1:]:
        mcp()
    else:
        sys.exit(main())
