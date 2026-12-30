"""Unprivileged worker. Only the host can grant access to a run or provider."""

import json
import os
import sys
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.request import Request, urlopen

CONFIG = Path("/tmp/member.json")


class Relay(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        size = int(self.headers.get("Content-Length", "-1"))
        if not 0 <= size <= 131072 or self.path not in self.server.paths:
            self.send_error(400)
            return
        print(
            json.dumps(
                {
                    "path": self.path,
                    "body": json.loads(self.rfile.read(size)),
                }
            ),
            flush=True,
        )
        reply = json.loads(sys.stdin.readline())
        self.send_response(reply["status"])
        self.send_header(
            "Content-Type",
            "text/event-stream" if self.path.startswith("/v1/") else "application/json",
        )
        self.end_headers()
        self.wfile.write(reply["body"].encode())


def bridge():
    config = json.loads(sys.stdin.readline())
    server = HTTPServer(("127.0.0.1", 8181), Relay)
    server.paths = {"/v1/chat/completions"} | {
        "/tools/" + t["name"] for t in config["tools"]
    }
    CONFIG.write_text(json.dumps(config))
    print("ready", flush=True)
    server.serve_forever()


def invoke(params, config):
    name = params["name"]
    if name not in {t["name"] for t in config["tools"]}:
        raise ValueError("Unknown tool")
    key = uuid.uuid4().hex
    data = json.dumps({"request_id": key, "arguments": params["arguments"]}).encode()
    if name in config["mutations"]:
        with open("/member/requests.jsonl", "ab") as journal:
            journal.write(
                json.dumps({"tool": name, "call": json.loads(data)}).encode() + b"\n"
            )
            journal.flush()
            os.fsync(journal.fileno())
    request = Request(
        "http://127.0.0.1:8181/tools/" + name,
        data=data,
        headers={"Content-Type": "application/json"},
    )
    for attempt in range(2):
        try:
            with urlopen(request, timeout=10) as response:
                text = response.read().decode()
            return {
                "content": [{"type": "text", "text": text}],
                "isError": "error" in json.loads(text),
            }
        except TimeoutError:
            if attempt:
                raise


def mcp():
    config = json.loads(CONFIG.read_text())
    serve_mcp(config, invoke)


def serve_mcp(config, handler):
    tools = config["tools"]
    for line in sys.stdin:
        msg = json.loads(line)
        if "id" not in msg:
            continue
        method = msg["method"]
        if method == "initialize":
            result = {
                "protocolVersion": msg["params"]["protocolVersion"],
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "smat", "version": "1"},
            }
        elif method == "tools/list":
            result = {"tools": tools}
        elif method == "tools/call":
            try:
                result = handler(msg["params"], config)
            except (OSError, ValueError, KeyError):
                result = {
                    "isError": True,
                    "content": [{"type": "text", "text": "Tool transport failed"}],
                }
        else:
            result = {}
        print(
            json.dumps({"jsonrpc": "2.0", "id": msg["id"], "result": result}),
            flush=True,
        )


def copilot():
    config = {
        "mcpServers": {
            "smat": {
                "type": "stdio",
                "command": "python",
                "args": ["-I", "/opt/bridge.py", "mcp"],
                "tools": ["*"],
                "deferTools": "never",
            }
        }
    }
    exe = "/opt/package/copilot"
    os.execv(
        exe,
        [
            exe,
            "--acp",
            "--stdio",
            "--no-auto-update",
            "--disable-builtin-mcps",
            "--no-ask-user",
            "--no-custom-instructions",
            "--available-tools",
            *(
                "smat-" + tool["name"]
                for tool in json.loads(CONFIG.read_text())["tools"]
            ),
            "--allow-tool=smat",
            "--additional-mcp-config=" + json.dumps(config),
        ],
    )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        bridge()
    elif sys.argv[1] == "mcp":
        mcp()
    else:
        copilot()
