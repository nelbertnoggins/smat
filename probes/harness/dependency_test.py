"""Offline pip resolution and module import control. No external requests."""

import argparse
import hashlib
import re
import tempfile
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from smat import sources
from smat.acquisition import Acquisition, OriginDenied, Origins
from smat.runner import host, prefix
from smat.runner.objects import Store

from .environment_test import HELPER, MIB, build_wheel, check, job

PIP = [
    "python", "-I", "-m", "pip", "--isolated", "install", "--no-index",
    "--find-links=/tmp", "--only-binary=:all:", "--no-cache-dir", "--no-compile",
    "--ignore-installed", "--target", str(prefix.PREFIX),
]
RECEIVE = 'import sys; open(sys.argv[1], "xb").write(sys.stdin.buffer.read())'


def sample(name, version, code, requires=""):
    dist = f"{name}-{version}.dist-info/"
    metadata = f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n"
    if requires:
        metadata += f"Requires-Dist: {requires}\n"
    return f"{name}-{version}-py3-none-any.whl", build_wheel(
        dist,
        {
            name + ".py": code.encode(),
            dist + "METADATA": metadata.encode(),
            dist + "WHEEL": b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        },
    )


def retain(store, wheels):
    """Only the HTTP response is simulated. Never contact a package host."""
    deny = Acquisition(
        tooling=Origins(policy="recommended", deny=["files.pythonhosted.org"])
    )
    objects = {}
    for name, data in wheels:
        digest = hashlib.sha256(data).hexdigest()
        url = "https://files.pythonhosted.org/fixture/" + name
        with patch("smat.sources._chunks", return_value=[data]) as transport:
            try:
                sources.acquire(store, deny, "tooling", url, digest)
            except OriginDenied:
                transport.assert_not_called()
            else:
                raise RuntimeError("Blocked acquisition succeeded")
            sources.acquire(store, Acquisition(), "tooling", url, digest)
            transport.assert_called_once()
        objects[name] = digest
    return objects


def exercise(image, requirement, wheels, script, *, missing=None):
    with tempfile.TemporaryDirectory() as root:
        store = Store(Path(root), uuid4().hex, object_limit=9 * MIB, task_limit=20 * MIB)
        objects = retain(store, wheels)
        with job(image) as run:
            run(["sh", "-ec", 'test "$(id -u)" = 10001; test "$(ls /sys/class/net)" = lo'])

            def supply(name):
                args = ["python", "-I", "-c", RECEIVE, "/tmp/" + name]
                run(args, store.read(objects[name]))

            for name in objects:
                if name != missing:
                    supply(name)
            if missing:
                # Verify pip did not silently accept the wrong version or publish a partial tree.
                failure = run([
                    "sh", "-ec", 'if "$@"; then exit 1; fi; test ! -e /tmp/smat-tools',
                    "pip-control", *PIP, requirement,
                ])
                check(
                    b"No matching distribution found for sample-number" in failure,
                    "Unexpected pip failure",
                )
                print("Missing compatible dependency: rejected, no prefix")
                supply(missing)
            run([*PIP, requirement])
            data = run(["python", "-I", "-c", HELPER, "freeze"], limit=9 * MIB)
        revision = hashlib.sha256(data).hexdigest()
        store.put(revision, [data])
        for digest in objects.values():
            store.remove(digest)
        with job(image) as run:
            run(["python", "-I", "-c", HELPER, "restore"], store.read(revision))
            command = (
                'test ! -e /tmp/*.whl; cd /tmp; PYTHONPATH=/tmp/smat-tools python -c "$1"'
            )
            output = run(["sh", "-ec", command, "import-control", script])
            check(output == b"42\n", "Unexpected parser result")
        store.remove(revision)
        check(not list(store.path.iterdir()), "Cleanup failed")
        print(requirement, "passed in a fresh offline job; prefix bytes:", len(data))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--pyyaml-wheel", type=Path)
    cli.add_argument("--sha256")
    args = cli.parse_args()
    if bool(args.pyyaml_wheel) != bool(args.sha256):
        cli.error("Supply both an operator-provided PyYAML wheel and its expected SHA-256")
    image = host.docker("image", "inspect", "--format", "{{.Id}}", "smat-runner:1")
    with job(image) as run:
        run(["python", "-I", "-c", """
from importlib.util import find_spec
import os
assert os.getuid() == 10001 and not os.access('/usr', os.W_OK)
assert all(find_spec(m) is None for m in ('yaml', 'sample_reader', 'sample_number'))
"""])
    print("Baseline: no yaml or fixture modules; non-root, no writable /usr")
    reader = sample(
        "sample_reader", "1.0",
        "from sample_number import parse\ndef read(s): return parse(s.split(':')[1])\n",
        "sample-number>=1,<2",
    )
    compatible = sample("sample_number", "1.0", "parse = int\n")
    incompatible = sample("sample_number", "2.0", "def parse(s): return -1\n")
    exercise(
        image, "sample-reader==1.0", [reader, incompatible, compatible],
        "from sample_reader import read; print(read('value: 42'))", missing=compatible[0],
    )
    if args.pyyaml_wheel:
        path = args.pyyaml_wheel
        match = re.fullmatch(r"(?i:pyyaml)-([0-9.]+)-[a-zA-Z0-9_.-]+\.whl", path.name)
        if not match or path.is_symlink() or not path.is_file():
            cli.error("Expected a regular PyYAML wheel with a numeric release")
        with path.open("rb") as wheel:
            data = wheel.read(9 * MIB + 1)
        if len(data) > 9 * MIB or hashlib.sha256(data).hexdigest() != args.sha256:
            cli.error("Wrong wheel digest or size")
        exercise(
            image, "PyYAML==" + match[1], [(path.name, data)],
            "import yaml; print(yaml.safe_load('value: 42')['value'])",
        )


if __name__ == "__main__":
    main()
