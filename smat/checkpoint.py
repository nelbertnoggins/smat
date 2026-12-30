"""Inspect a stopped worker's private volume inside a disposable container.

Executed with isolated Python from the pinned image. No journal data crosses
back to the host. Only a matching successful MCP receipt authorizes reload.
"""

import json
import os
import sys
from pathlib import Path
from uuid import UUID


def verify(session, wait_id, *, root=Path("/member"), workspace=None):
    if not (workspace if workspace is not None else root / "work/.git").is_dir():
        return False
    journal = root / ".copilot/session-state" / str(UUID(session)) / "events.jsonl"
    last_wait = None
    with journal.open() as events:
        for line in events:
            entry = json.loads(line)
            if entry["type"] != "tool.execution_complete":
                continue
            data = entry["data"]
            if not data.get("success"):
                continue
            try:
                result = json.loads(data["result"]["content"])["result"]
                if "due_at" in result:
                    last_wait = result["wait_id"]
            except (KeyError, ValueError, TypeError):
                continue
        os.fsync(events.fileno())
    return last_wait == wait_id


if __name__ == "__main__":
    sys.exit(0 if verify(*sys.argv[1:]) else 1)
