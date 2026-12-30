"""stdio MCP server for a single process lease. No database or lease token."""

import json
import os
import socket
import sys

if __name__ == "__main__":
    sys.path.insert(0, "/opt/smat")

from smat.tools import PROCESS_TOOLS
from smat.worker.bridge import serve_mcp


def invoke(params, config):
    if params["name"] not in {t["name"] for t in config["tools"]}:
        raise ValueError("Unavailable tool")
    with socket.socket(socket.AF_UNIX) as conn:
        conn.settimeout(15)
        conn.connect(os.environ["SMAT_CHANNEL"])
        conn.sendall(json.dumps(params).encode() + b"\n")
        with conn.makefile("rb") as reply:
            data = reply.readline().decode()
        return {
            "content": [{"type": "text", "text": data}],
            "isError": "error" in json.loads(data),
        }


if __name__ == "__main__":
    serve_mcp(
        {"tools": [t for t in PROCESS_TOOLS if t["name"] in sys.argv[1:]]}, invoke
    )
