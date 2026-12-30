"""Linux session leader. Its private lifeline closes even on supervisor SIGKILL."""

import ctypes
import os
import select
import signal
import subprocess
import sys
import time
from pathlib import Path

PR_SET_CHILD_SUBREAPER = 36


def run(lifeline, command):
    # Adopt double-forked descendants. Never look up a saved PID/PGID. Only
    # signal our own group or un-reaped direct children of this single thread.
    if os.getsid(0) != os.getpid() or ctypes.CDLL(None).prctl(
        PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0
    ):
        raise RuntimeError("Cannot own peer process tree")
    child = subprocess.Popen(command)
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    for fd in (0, 1):
        os.close(fd)
    while child.poll() is None and not select.select([lifeline], [], [], 0.05)[0]:
        pass
    # EOF on dispatcher stdin gives the CLI time to flush its native journal.
    try:
        child.wait(timeout=3)
    except subprocess.TimeoutExpired:
        pass
    os.killpg(os.getpgrp(), signal.SIGTERM)
    deadline = time.monotonic() + 1
    children = Path("/proc/thread-self/children")
    while True:
        try:
            if os.waitpid(-1, os.WNOHANG)[0]:
                continue
        except ChildProcessError:
            return
        if time.monotonic() >= deadline:
            for pid in children.read_text().split():
                os.kill(int(pid), signal.SIGKILL)
        time.sleep(0.02)


if __name__ == "__main__":
    # The other inherited descriptor is an exclusive per-member lock; it
    # remains held through the last waitpid and isn't passed to the dispatcher.
    run(int(sys.argv[1]), sys.argv[2:])
