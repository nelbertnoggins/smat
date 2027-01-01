"""Stage 11.4 offline control. No account, public requests or image rebuild."""

import hashlib
import io
import json
import socket
import tempfile
import time
import zipfile
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from smat.runner import host, prefix
from smat.runner.objects import Installation, Store

MIB = 1024 * 1024
WHEEL = "sample_cli-1.0-py3-none-any.whl"
WHEEL_SHA256 = "a3f2a94a2f8d4087857c229b8b286a238e6782e6eb3a97d36b4efb6ae9023b51"
INSTALL = (
    "python",
    "-I",
    "-m",
    "pip",
    "--isolated",
    "install",
    "--no-index",
    "--no-deps",
    "--no-cache-dir",
    "--no-compile",
    "--target",
    str(prefix.PREFIX),
    "/tmp/" + WHEEL,
)
HELPER = Path(prefix.__file__).read_text()


def fixture():
    """Build the same tiny, genuine wheel locally on every run."""
    dist = "sample_cli-1.0.dist-info/"
    files = {
        "sample_cli.py": b'def main(): print("sample-cli 1.0")\n',
        dist + "METADATA": b"Metadata-Version: 2.1\nName: sample-cli\nVersion: 1.0\n",
        dist + "WHEEL": b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        dist + "entry_points.txt": b"[console_scripts]\nsample-cli=sample_cli:main\n",
    }
    return build_wheel(dist, files)


def build_wheel(dist, files):
    record = dist + "RECORD"
    files[record] = "".join(f"{name},,\n" for name in [*files, record]).encode()
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as z:
        for name, content in files.items():
            z.writestr(zipfile.ZipInfo(name), content)
    return output.getvalue()


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


@contextmanager
def job(image):
    first, second = socket.socketpair()
    with first, second, host.disposable(image) as cid:

        def run(args, data=b"", limit=host.LIMIT):
            code, output, large = host.pipe(
                first, cid, args, time.monotonic() + 30, limit, data
            )
            check(not code and not large, f"Offline step failed: {args[0]} ({code})")
            return output

        yield run


def install(image, wheel):
    with job(image) as run:
        receive = 'import sys; open(sys.argv[1], "xb").write(sys.stdin.buffer.read())'
        run(["python", "-I", "-c", receive, "/tmp/" + WHEEL], wheel)
        run(INSTALL)
        return run(["python", "-I", "-c", HELPER, "freeze"], limit=9 * MIB)


def replay(image, data):
    with job(image) as run:
        run(["python", "-I", "-c", HELPER, "restore"], data)
        script = """
            test ! -e /tmp/task
            test ! -e /tmp/*.whl
            test "$(ls /sys/class/net)" = lo
            cd /tmp/smat-tools
            test ! -e previous-job
            PYTHONPATH=$PWD bin/sample-cli
            touch previous-job
            rm sample_cli.py
        """
        result = run(["sh", "-ec", script])
        check(result == b"sample-cli 1.0\n", "Unexpected tool output")


def main():
    image = host.docker("image", "inspect", "--format", "{{.Id}}", "smat-runner:1")
    with job(image) as run:
        inspect = """
import importlib.util, json, os, platform, shutil, sys
print(json.dumps(dict(uid=os.getuid(), system=platform.system(),
    architecture=platform.machine(), abi=sys.implementation.cache_tag,
    go=shutil.which('go'), mkdocs=shutil.which('mkdocs'),
    renderer=importlib.util.find_spec('mkdocs') is not None)))
"""
        info = json.loads(run(["python", "-I", "-c", inspect]))
    check(info["uid"] == 10001, "Unexpected runner user")
    check(not any(info[k] for k in ("go", "mkdocs", "renderer")), "Baseline changed")
    print("Baseline:", image, info, flush=True)
    with tempfile.TemporaryDirectory() as root:
        task = uuid4().hex

        def reopen():
            return Store(Path(root), task, object_limit=9 * MIB, task_limit=20 * MIB)

        store = reopen()
        wheel = fixture()
        source = WHEEL_SHA256
        store.put(source, [wheel])
        start = time.monotonic()
        data = install(image, store.read(source))
        revision = hashlib.sha256(data).hexdigest()
        store.put(revision, [data])
        receipt = Installation(task, image, INSTALL, (source,), revision)
        print("Wheel:", source, len(wheel), "bytes")
        elapsed = round(time.monotonic() - start, 2)
        print("Installed:", revision, len(data), "bytes in", elapsed, "s")
        store.remove(source)
        for attempt in (1, 2):
            start = time.monotonic()
            replay(image, receipt.load(reopen(), image))
            elapsed = round(time.monotonic() - start, 2)
            print("Fresh job", attempt, "passed in", elapsed, "s")
        store.remove(revision)
        check(not list(store.path.iterdir()), "Object cleanup failed")
        print("Cleanup passed. Scripted jobs only; no public acquisition or inference.")


if __name__ == "__main__":
    main()
