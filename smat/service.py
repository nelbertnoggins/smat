"""In-container parent for detached process supervisors. No TCP listener."""

import json
import os
import re
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

from .db import migrate
from .direct import LOGIN, Profile
from .process_runtime import HOME, boundary

SOCKET = "/tmp/smat-service.sock"


def request(action, run=None, profile=None):
    data = {"action": action, "run": run}
    if profile:
        data.update(
            provider=profile.provider, model=profile.model, effort=profile.effort
        )
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(5)
        try:
            client.connect(SOCKET)
            client.sendall(json.dumps(data).encode() + b"\n")
            return json.loads(client.makefile("rb").readline(2048))["result"]
        except (OSError, ValueError, KeyError):
            raise ValueError("Application unavailable; start it with smat up") from None


def dispatch(data, children):
    action, run = data["action"], data["run"]
    if action == "ready":
        return True
    if not re.fullmatch("[a-f0-9]{32}", run):
        raise ValueError("Invalid run ID")
    if action == "alive":
        return run in children
    if action != "start" or run in children:
        return False
    profile = Profile(
        os.environ["SMAT_IMAGE_ID"], data["provider"], data["model"], data.get("effort")
    )
    args = [
        sys.executable,
        "-m",
        "smat",
        "recover",
        run,
        "--provider",
        profile.provider,
    ]
    if profile.provider == LOGIN:
        args.extend(["--model", profile.model])
        if profile.effort:
            args.extend(["--effort", profile.effort])
    children[run] = subprocess.Popen(
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        start_new_session=True,
    )
    return True


def main():
    boundary()
    os.umask(0o077)
    marker = HOME / ".smat-home"
    if sys.argv[1:] in (["init"], ["init", "--adopt-dedicated-home"]):
        if not marker.exists():
            if len(sys.argv) == 2 and any(HOME.iterdir()):
                raise SystemExit(
                    "Use an empty home or explicitly adopt a trusted dedicated SMAT home"
                )
            with marker.open("x") as f:
                f.write("SMAT 1\n")
        if marker.is_symlink() or marker.read_text() != "SMAT 1\n":
            raise SystemExit("Invalid home")
        print("Initialized dedicated /smat-home; keep it private.")
        return
    if marker.is_symlink() or not marker.is_file() or marker.read_text() != "SMAT 1\n":
        raise SystemExit("Initialize the dedicated home first")
    migrate()
    stopping = False

    def stop(*_):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    children = {}
    with socket.socket(socket.AF_UNIX) as server:
        Path(SOCKET).unlink(missing_ok=True)
        server.bind(SOCKET)
        server.listen()
        server.settimeout(0.2)
        while not stopping:
            for run, child in list(children.items()):
                if child.poll() is not None:
                    del children[run]
            try:
                conn, _ = server.accept()
            except TimeoutError:
                continue
            with conn:
                conn.settimeout(2)
                try:
                    data = json.loads(conn.makefile("rb").readline(2048))
                    result = dispatch(data, children)
                    conn.sendall(json.dumps({"result": result}).encode() + b"\n")
                except (ValueError, OSError, KeyError, TypeError):
                    pass
        for child in children.values():
            child.terminate()
        until = time.monotonic() + 20
        while (
            any(c.poll() is None for c in children.values())
            and time.monotonic() < until
        ):
            time.sleep(0.1)


if __name__ == "__main__":
    main()
