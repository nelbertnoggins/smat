"""Host-only, stdlib Docker broker. Peers cannot select mounts, flags, images or network."""

import argparse
import io
import json
import os
import re
import runpy
import selectors
import socket
import subprocess
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

# bin/smat uses python -I; load the same stdlib-only helper sent to the guest.
MAX_ENCODED = runpy.run_path(str(Path(__file__).with_name("prefix.py")))["MAX_ENCODED"]
MAX = 48 * 1024 * 1024
LIMIT = 16384
INSPECT_LIMIT = 4096
INSTALL_FILES = 128
INSPECTION_FILES = 32
INPUTS = 512 * 1024 * 1024
INSPECTION = 32 * 1024 * 1024
SIZE_DIGITS = len(str(MAX_ENCODED))
STAGE_SECONDS = 90  # Per setup or seal; independent of command execution.
CHUNK = 65536
JOB_PIDS = 4096  # Per disposable job, including threads.


def frame(message, size=0):
    """A bounded JSON line and the length of the opaque stream that follows."""
    line = json.dumps(message).encode() + b"\n"
    if len(line) > MAX or not 0 <= size <= MAX_ENCODED:
        raise ValueError("Oversized runner message")
    return str(size).encode() + b" " + line


def receive(header):
    size, line = header.split(b" ", 1)
    if (
        not size.isdigit()
        or len(size) > SIZE_DIGITS
        or int(size) > MAX_ENCODED
        or len(line) > MAX
        or not line.endswith(b"\n")
    ):
        raise ValueError("Invalid runner frame")
    return line, int(size)


def chunks(stream, size):
    while size:
        data = stream.read(min(size, CHUNK))
        if not data:
            raise ValueError("Truncated runner frame")
        size -= len(data)
        yield data


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=15).strip()


class Cancelled(Exception):
    pass


def pipe(conn, cid, args, deadline, limit, data=b"", *, sink=None):
    """Bound both output and time, even for hooks, daemons and noisy children."""
    if isinstance(data, bytes):
        data = io.BytesIO(data)
    pending = memoryview(data.read(CHUNK))
    proc = subprocess.Popen(
        ["docker", "exec", "-i", cid, *args],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    out = bytearray()
    count = 0
    truncated = False
    try:
        with selectors.DefaultSelector() as sel:
            sel.register(conn, selectors.EVENT_READ)
            sel.register(proc.stdout, selectors.EVENT_READ)
            if pending:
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
                        n = os.write(proc.stdin.fileno(), pending[:4096])
                        pending = pending[n:] or memoryview(data.read(CHUNK))
                        if not pending:
                            sel.unregister(proc.stdin)
                            proc.stdin.close()
                    else:
                        part = os.read(proc.stdout.fileno(), 65536)
                        if not part:
                            return proc.wait(timeout=3), bytes(out), truncated
                        keep = part[:limit - count]
                        truncated |= len(keep) != len(part)
                        if sink is None:
                            out.extend(keep)
                        else:
                            sink.write(keep)
                        count += len(keep)
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
        proc.stdout.close()
        proc.stdin.close()


def pid_usage(cid):
    """Read job-wide cgroup v2 counters before removal, outside command output."""
    usage = {"limit": None, "peak": None, "denied": None}
    try:
        # Read independently: older kernels may provide events but no peak.
        # Shell builtins avoid extra forks when the job has little headroom.
        probe = subprocess.run(
            ["docker", "exec", cid, "/bin/sh", "-c", """
                cd /sys/fs/cgroup || exit 1
                read -r n <pids.max && echo limit "$n"
                read -r n <pids.peak && echo peak "$n"
                while read -r key n; do
                    if [ "$key" = max ]; then echo denied "$n"; fi
                done <pids.events
            """],
            capture_output=True, timeout=2,
        )
        for line in probe.stdout.splitlines():
            if match := re.fullmatch(rb"(limit|peak|denied) ([0-9]{1,20})", line):
                usage[match[1].decode()] = int(match[2])
    except (OSError, subprocess.SubprocessError):
        pass  # Telemetry must not replace the actual command result.
    return usage


def check_bridge(bridge, *, startup=False):
    """Accept only an explicitly marked, dedicated external Docker bridge."""
    if not re.fullmatch("[0-9a-f]{64}", bridge):
        raise ValueError("Expected the full experimental Docker network ID")
    (network,) = json.loads(docker("network", "inspect", bridge))
    if (
        network["Id"] != bridge
        or network["Driver"] != "bridge"
        or network["Scope"] != "local"
        or network["Internal"]
        or network["Name"] == "bridge"
        or (network.get("Labels") or {}).get("org.smat.experimental") != "bridge"
        or (startup and network["Containers"])
    ):
        raise ValueError("Expected a dedicated, labelled experimental bridge")


@contextmanager
def disposable(image, *, environment=False, bridge=None):
    """Only the broker can supply the optional pinned network ID."""
    if bridge is not None:
        check_bridge(bridge)
        environment = True
    # Inputs and expanded files coexist on tmpfs and count against memory.
    memory = "3g" if environment else "512m"
    name = "smat-job-" + uuid4().hex
    try:
        cid = docker(
            "run",
            "-d",
            "--rm",
            "--pull=never",
            "--name",
            name,
            "--network=" + (bridge or "none"),
            "--read-only",
            "--user=10001:10001",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--cgroupns=private",
            f"--pids-limit={JOB_PIDS}",
            f"--memory={memory}",
            f"--memory-swap={memory}",
            "--cpus=1",
            "--log-driver=none",
            f"--tmpfs=/tmp:rw,exec,nosuid,nodev,size={2048 if environment else 192}m,mode=1777",
            "-e",
            "HOME=/tmp",
            # Docker CLI proxy defaults can contain credentials. Clear both
            # cases for both network profiles.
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
            str(315 + 2 * STAGE_SECONDS) if environment else "345",
        )
        if not re.fullmatch("[0-9a-f]{64}", cid):
            raise ValueError
        if bridge:
            networks = json.loads(docker(
                "inspect", "--format", "{{json .NetworkSettings.Networks}}", cid
            ))
            if [n["NetworkID"] for n in networks.values()] != [bridge]:
                raise ValueError("Unexpected job network")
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
    with open('/tmp/inputs/' + name, 'xb') as f:
        while length:
            data = sys.stdin.buffer.read(min(length, 65536))
            if not data:
                raise ValueError
            f.write(data)
            length -= len(data)
print(json.dumps(dict(system=platform.system(), architecture=platform.machine(),
                      abi=sys.implementation.cache_tag)))
"""


def helper(mode):
    return ["python", "-I", "-c", Path(__file__).with_name("prefix.py").read_text(), mode]


def execute(conn, image, job, attachment=None, size=0, sink=None, *, bridge=None):
    if not isinstance(job, dict) or job.pop("bridge", None) != bridge or (bridge and size):
        raise ValueError("Runner profile mismatch or unexpected tooling")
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
    if bool(size) != bool(staged or restore) or not 0 <= size <= MAX_ENCODED:
        raise ValueError
    if staged:
        inputs = job.pop("inspect_metadata" if inspect else "install")
        if (
            restore
            or not isinstance(inputs, list)
            or not 1 <= len(inputs) <= (INSPECTION_FILES if inspect else INSTALL_FILES)
            or job["capture"]
            or set(job) != {"cwd", "capture"}
        ):
            raise ValueError
        for name, length in inputs:
            if (
                not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.+-]{0,199}", name)
                or type(length) is not int
                or length <= 0
            ):
                raise ValueError
        if not inspect and sink is None:
            raise ValueError
        if size > (INSPECTION if inspect else INPUTS) or sum(n for _, n in inputs) != size:
            raise ValueError
    environment = restore or (staged and not inspect)
    with disposable(image, environment=environment, bridge=bridge) as cid:
        guest = ["python", "-I", "/guest.py"]
        deadline = time.monotonic() + (STAGE_SECONDS if environment else 20)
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
            return {
                "state": "timeout",
                "pids": pid_usage(cid),
                "command_network": "bridge" if bridge else "offline",
            }
        result = {
            "state": "finished",
            "command_network": "bridge" if bridge else "offline",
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
                status, _, large = pipe(
                    conn, cid, helper("freeze"), time.monotonic() + STAGE_SECONDS,
                    MAX_ENCODED, sink=sink
                )
                if status or large:
                    result.update(state="failed", error="Missing, unsafe or oversized /tmp/smat-tools prefix")

        if job["capture"]:
            status, files, large = pipe(
                conn, cid, [*guest, "collect"], time.monotonic() + 15, MAX
            )
            if status or large:
                raise ValueError
            result["files"] = json.loads(files)
        result["pids"] = pid_usage(cid)
        return result


def serve(conn, image, line, attachment, size, reply, *, bridge=None):
    """Spool only in the broker; private files die with the job or process."""
    with tempfile.TemporaryFile() as sink:
        try:
            job = json.loads(line)
            if bridge and not size and job == {"check_bridge": bridge}:
                check_bridge(bridge)
                result = {"state": "ready"}
            else:
                result = execute(conn, image, job, attachment, size, sink, bridge=bridge)
        except (
            OSError, Cancelled, ValueError, KeyError, TypeError, subprocess.SubprocessError,
        ):
            result = {"state": "failed", "error": "Runner or capture failed"}
        length = sink.tell() if result["state"] == "finished" else 0
        sink.seek(0)
        reply(frame(result, length), chunks(sink, length))


def stage(stream, size, dest):
    """Relay marks each fixed-size chunk so a disconnected sender can abort."""
    while size:
        marker = stream.read(1)
        if marker == b"-":
            return False
        if marker != b"+":
            raise ValueError("Invalid chunk marker")
        length = min(CHUNK, size)
        for part in chunks(stream, length):
            if dest is not None:
                dest.write(part)
        size -= length
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app")
    parser.add_argument("--experimental-bridge")
    args = parser.parse_args()
    bridge = args.experimental_bridge
    if bridge is not None:
        try:
            check_bridge(bridge, startup=True)
        except (ValueError, KeyError, subprocess.SubprocessError):
            parser.error("Use an empty external bridge labelled org.smat.experimental=bridge by full ID")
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
            args.app,
            "python",
            "-m",
            "smat.runner.relay",
            image + ("/" + bridge if bridge else ""),
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as app:

        def respond(key, header, parts=()):
            with write:
                app.stdin.write(key + b" " + header)
                for part in parts:
                    app.stdin.write(part)
                app.stdin.flush()

        def run(key, conn, body, data, size):
            try:
                with conn, data:
                    data.seek(0)
                    serve(conn, image, body, data, size,
                          lambda header, parts: respond(key, header, parts), bridge=bridge)
            finally:
                pending.pop(key).close()

        profile = f"EXTERNAL experimental bridge {bridge}" if bridge else "offline"
        print(f"SMAT {profile} runner:", image, flush=True)
        try:
            while line := app.stdout.readline(MAX + 48):
                key, body = line.split(b" ", 1)
                if not re.fullmatch(b"[a-f0-9]{32}", key) or not line.endswith(b"\n"):
                    raise ValueError("Invalid request")
                if body == b"cancel\n":
                    if control := pending.get(key):
                        control.close()
                    continue
                body, size = receive(body)
                if key in pending or len(pending) >= 2:
                    stage(app.stdout, size, None)
                    respond(key, frame({"state": "busy"}))
                    continue
                data = tempfile.TemporaryFile()
                if not stage(app.stdout, size, data):
                    data.close()
                    continue
                pending[key], conn = socket.socketpair()
                threading.Thread(target=run, args=(key, conn, body, data, size)).start()
        finally:
            for control in list(pending.values()):
                control.close()
            app.stdin.close()


if __name__ == "__main__":
    main()
