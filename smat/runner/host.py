"""Host-only, stdlib Docker broker. No API for mounts, flags, images or network."""

import json
import os
import re
import selectors
import socket
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

MAX = 48 * 1024 * 1024
LIMIT = 16384
INSPECT_LIMIT = 4096
INPUTS = 9 * 1024 * 1024
ATTACHMENT = 17 * 1024 * 1024


def frame(message, attachment=b""):
    """Length + bounded JSON line, then exactly that many opaque bytes."""
    line = json.dumps(message).encode() + b"\n"
    if len(line) > MAX or len(attachment) > ATTACHMENT:
        raise ValueError("Oversized runner message")
    return str(len(attachment)).encode() + b" " + line, attachment


def receive(stream, header=None):
    header = stream.readline(MAX + 12) if header is None else header
    size, line = header.split(b" ", 1)
    if (
        not size.isdigit()
        or len(size) > 8
        or int(size) > ATTACHMENT
        or len(line) > MAX
        or not line.endswith(b"\n")
    ):
        raise ValueError("Invalid runner frame")
    data = stream.read(int(size))
    if len(data) != int(size):
        raise ValueError("Truncated runner frame")
    return line, data


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=15).strip()


class Cancelled(Exception):
    pass


def pipe(conn, cid, args, deadline, limit, data=b""):
    """Bound both output and time, even for hooks, daemons and noisy children."""
    proc = subprocess.Popen(
        ["docker", "exec", "-i", cid, *args],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    out = bytearray()
    sent = 0
    truncated = False
    try:
        with selectors.DefaultSelector() as sel:
            sel.register(conn, selectors.EVENT_READ)
            sel.register(proc.stdout, selectors.EVENT_READ)
            if data:
                sel.register(proc.stdin, selectors.EVENT_WRITE)
            else:
                proc.stdin.close()
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError
                for key, _ in sel.select(remaining):
                    if key.fileobj is conn:
                        raise Cancelled
                    if key.fileobj is proc.stdin:
                        sent += os.write(proc.stdin.fileno(), data[sent : sent + 4096])
                        if sent == len(data):
                            sel.unregister(proc.stdin)
                            proc.stdin.close()
                    else:
                        part = os.read(proc.stdout.fileno(), 65536)
                        if not part:
                            return proc.wait(timeout=3), bytes(out), truncated
                        truncated |= len(part) + len(out) > limit
                        out.extend(part[: limit - len(out)])
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
        proc.stdout.close()
        proc.stdin.close()


@contextmanager
def disposable(image):
    """Use the same fixed offline boundary for jobs and installation probes."""
    name = "smat-job-" + uuid4().hex
    try:
        cid = docker(
            "run",
            "-d",
            "--rm",
            "--pull=never",
            "--name",
            name,
            "--network=none",
            "--read-only",
            "--user=10001:10001",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--pids-limit=96",
            "--memory=512m",
            "--memory-swap=512m",
            "--cpus=1",
            "--log-driver=none",
            "--tmpfs=/tmp:rw,exec,nosuid,nodev,size=192m,mode=1777",
            "-e",
            "HOME=/tmp",
            # Docker CLI proxy defaults can contain credentials. Clear both
            # cases even though the job has no external network interface.
            *(
                item
                for name in (
                    "HTTP_PROXY",
                    "HTTPS_PROXY",
                    "NO_PROXY",
                    "ALL_PROXY",
                    "FTP_PROXY",
                )
                for key in (name, name.lower())
                for item in ("-e", key + "=")
            ),
            "-e",
            "PYTHONDONTWRITEBYTECODE=1",
            "-e",
            "GIT_AUTHOR_NAME=SMAT",
            "-e",
            "GIT_AUTHOR_EMAIL=smat@localhost",
            "-e",
            "GIT_COMMITTER_NAME=SMAT",
            "-e",
            "GIT_COMMITTER_EMAIL=smat@localhost",
            "--entrypoint=/usr/bin/sleep",
            image,
            "345",
        )
        if not re.fullmatch("[0-9a-f]{64}", cid):
            raise ValueError
        yield cid
    finally:
        # sleep as PID 1 also bounds lifetime if the broker itself disappears.
        subprocess.run(
            ["docker", "rm", "-f", name],
            check=True,
            timeout=10,
            stdout=subprocess.DEVNULL,
        )


RECEIVE = """
import json, os, platform, sys
os.mkdir('/tmp/inputs')
for name, length in json.loads(sys.argv[1]):
    data = sys.stdin.buffer.read(length)
    if len(data) != length:
        raise ValueError
    with open('/tmp/inputs/' + name, 'xb') as f:
        f.write(data)
print(json.dumps(dict(system=platform.system(), architecture=platform.machine(),
                      abi=sys.implementation.cache_tag)))
"""


def helper(mode):
    return ["python", "-I", "-c", Path(__file__).with_name("prefix.py").read_text(), mode]


def execute(conn, image, job, attachment=b""):
    command, seconds, cwd = job.pop("command"), job.pop("seconds"), job["cwd"]
    if (
        not isinstance(command, str)
        or not 1 <= len(command) <= 8192
        or type(seconds) is not int
        or not 1 <= seconds <= 300
        or not isinstance(cwd, str)
    ):
        raise ValueError
    inspect = "inspect_metadata" in job
    staged = inspect or "install" in job
    restore = job.pop("restore", False)
    if bool(attachment) != bool(staged or restore) or len(attachment) > ATTACHMENT:
        raise ValueError
    if staged:
        inputs = job.pop("inspect_metadata" if inspect else "install")
        if (
            restore
            or not isinstance(inputs, list)
            or not 1 <= len(inputs) <= 32
            or job["capture"]
            or set(job) != {"cwd", "capture"}
        ):
            raise ValueError
        for name, size in inputs:
            if (
                not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.+-]{0,199}", name)
                or type(size) is not int
                or size <= 0
            ):
                raise ValueError
        if len(attachment) > INPUTS or sum(size for _, size in inputs) != len(attachment):
            raise ValueError
    with disposable(image) as cid:
        guest = ["python", "-I", "/guest.py"]
        deadline = time.monotonic() + 20
        if staged:
            setup = ["python", "-I", "-c", RECEIVE, json.dumps(inputs)]
            code, platform, _ = pipe(conn, cid, setup, deadline, LIMIT, attachment)
            directory = "/tmp/inputs"
        else:
            code, _, _ = pipe(
                conn, cid, [*guest, "setup"], deadline, LIMIT, json.dumps(job).encode()
            )
            directory = "/tmp/task/" + cwd
            if not code and restore:
                code, _, _ = pipe(conn, cid, helper("restore"), deadline, LIMIT, attachment)
                command = 'export PATH="/tmp/smat-tools/bin:$PATH" PYTHONPATH=/tmp/smat-tools; ' + command
        if code:
            raise ValueError
        start = time.monotonic()
        try:
            code, out, truncated = pipe(
                conn,
                cid,
                [
                    "/bin/sh",
                    "-c",
                    'cd -- "$1" && exec /bin/sh -c "$2"',
                    "smat",
                    directory,
                    command,
                ],
                start + seconds,
                INSPECT_LIMIT if inspect else LIMIT,
            )
        except TimeoutError:
            return {"state": "timeout"}
        result = {
            "state": "finished",
            "exit_code": code,
            "output": out.decode(errors="replace"),
            "truncated": truncated,
            "elapsed_ms": int((time.monotonic() - start) * 1000),
        }
        if staged:
            result["platform"] = json.loads(platform)
        if staged and not inspect:
            if code:
                result.update(state="failed", error="Installer exited nonzero; no environment saved")
            else:
                status, data, large = pipe(
                    conn, cid, helper("freeze"), time.monotonic() + 15, ATTACHMENT
                )
                if status or large:
                    result.update(state="failed", error="Missing, unsafe or oversized /tmp/smat-tools prefix")
                else:
                    result["attachment"] = data
        if job["capture"]:
            status, files, large = pipe(
                conn, cid, [*guest, "collect"], time.monotonic() + 15, MAX
            )
            if status or large:
                raise ValueError
            result["files"] = json.loads(files)
        return result


def serve(conn, image, line, attachment=b""):
    try:
        return execute(conn, image, json.loads(line), attachment)
    except (
        OSError,
        Cancelled,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ):
        return {"state": "failed", "error": "Runner or capture failed"}


def main():
    image = docker("image", "inspect", "--format", "{{.Id}}", "smat-runner:1")
    if not re.fullmatch("sha256:[a-f0-9]{64}", image):
        raise SystemExit("Invalid runner image")
    pending = {}
    write = threading.Lock()
    with subprocess.Popen(
        [
            "docker",
            "exec",
            "-i",
            sys.argv[1],
            "python",
            "-m",
            "smat.runner.relay",
            image,
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as app:

        def respond(key, result):
            attachment = result.pop("attachment", b"")
            line, data = frame(result, attachment)
            with write:
                app.stdin.write(key + b" " + line)
                app.stdin.write(data)
                app.stdin.flush()

        def run(key, conn, body, data):
            try:
                with conn:
                    respond(key, serve(conn, image, body, data))
            finally:
                pending.pop(key).close()

        print("SMAT offline runner:", image, flush=True)
        try:
            while line := app.stdout.readline(MAX + 48):
                key, body = line.split(b" ", 1)
                if not re.fullmatch(b"[a-f0-9]{32}", key) or not line.endswith(b"\n"):
                    raise ValueError("Invalid request")
                if body == b"cancel\n":
                    if control := pending.get(key):
                        control.close()
                    continue
                body, data = receive(app.stdout, body)
                if key in pending or len(pending) >= 2:
                    respond(key, {"state": "busy"})
                else:
                    pending[key], conn = socket.socketpair()
                    threading.Thread(target=run, args=(key, conn, body, data)).start()
        finally:
            for control in list(pending.values()):
                control.close()
            app.stdin.close()


if __name__ == "__main__":
    main()
