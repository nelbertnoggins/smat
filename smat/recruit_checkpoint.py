"""Executed by the supervisor inside the worker before its first recruitment."""

import json
import os
import sys
import time
from pathlib import Path
from uuid import UUID


def synced(session, root=Path("/member")):
    # Copilot batches its initial writes. A controller crash immediately after
    # an early admission must not leave an empty, unloadable native session.
    path = root / ".copilot/session-state" / str(UUID(session)) / "events.jsonl"
    deadline = time.monotonic() + 4
    while time.monotonic() < deadline:
        try:
            with path.open() as events:
                if any(json.loads(line)["type"] == "user.message" for line in events):
                    os.fsync(events.fileno())
                    return True
        except (FileNotFoundError, json.JSONDecodeError):
            pass
        time.sleep(0.05)
    return False


if __name__ == "__main__":
    sys.exit(0 if synced(sys.argv[1]) else 1)
