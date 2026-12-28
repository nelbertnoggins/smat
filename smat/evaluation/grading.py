"""Run untrusted answers in disposable sandboxes. Compare only on the host."""

import asyncio
import json
from uuid import uuid4

from .tasks import TASKS

HIDDEN = {
    "parallel": (
        ("ranges", [], []),
        ("ranges", [-4, -3, 1, 1, 0], [[-4, -3], [0, 1]]),
        ("ranges", [7, 7, 7], [[7, 7]]),
        ("ranges", [4, 1, 3, 5, -1], [[-1, -1], [1, 1], [3, 5]]),
        ("counts", [], {}),
        ("counts", ["", " \t", "a"], {"a": 1}),
        ("counts", ["ß", "ss", "S"], {"ss": 2, "s": 1}),
        ("counts", [" a b", "A b\n", "B"], {"a b": 2, "b": 1}),
    ),
    "sequential": (
        ("step", [4, "take 6"], 4),
        ("ledger", ["undo", "undo"], [0, 0]),
        ("ledger", ["take 2", "add 1", "take 1"], [0, 1, 0]),
        ("ledger", ["add 10", "add 3", "undo", "undo", "undo"], [10, 13, 10, 0, 0]),
        ("ledger", ["add 3", "take 2", "undo", "take 3"], [3, 1, 3, 0]),
        ("ledger", ["add 8", "take 0", "undo", "undo"], [8, 8, 8, 0]),
        ("ledger", ["add 4", "take 5", "take 6", "undo"], [4, 4, 4, 0]),
        ("ledger", ["add 1", "undo", "add 2", "undo"], [1, 0, 2, 0]),
    ),
}

DRIVER = """
import json, sys
source, inputs = json.load(sys.stdin)
ns = {}
exec(compile(source, "solution.py", "exec"), ns)
answers = []
for name, arg in inputs:
    try:
        args = arg if name == "step" else [arg]
        answers.append(ns[name](*args))
    except Exception:
        answers.append(None)
print(json.dumps(answers, allow_nan=False))
"""


def compare(raw, cases):
    try:
        answers = json.loads(raw)
        if not isinstance(answers, list) or len(answers) != len(cases):
            return []
        return [
            i
            for i, answer in enumerate(answers)
            if json.dumps(answer, sort_keys=True)
            == json.dumps(cases[i][2], sort_keys=True)
        ]
    except (ValueError, RecursionError):
        return []


async def grade(image, source, cases):
    # No worker volume, provider, host mounts, test oracle or shell. Bound even
    # malicious stdout before parsing, and remove the container on cancellation.
    name = "smat-grade-" + uuid4().hex
    proc = await asyncio.create_subprocess_exec(
        "docker",
        "run",
        "--name",
        name,
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--pids-limit=8",
        "--cpus=1",
        "--ulimit=cpu=4:5",
        "--memory=96m",
        "--user=10001:10001",
        "--log-driver=none",
        "--entrypoint=python",
        "-i",
        image,
        "-I",
        "-B",
        "-c",
        DRIVER,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        limit=65536,
    )
    try:
        async with asyncio.timeout(6):
            proc.stdin.write(
                json.dumps([source, [(name, arg) for name, arg, _ in cases]]).encode()
            )
            proc.stdin.close()
            try:
                await proc.stdout.readexactly(65537)
                return []
            except asyncio.IncompleteReadError as eof:
                status = await proc.wait()
                if status in (125, 126, 127):
                    raise RuntimeError("Cannot start grading sandbox")
                return compare(eof.partial, cases) if status == 0 else []
    except TimeoutError:
        return []
    finally:
        rm = await asyncio.create_subprocess_exec(
            "docker", "rm", "-f", name, stdout=asyncio.subprocess.DEVNULL
        )
        if await rm.wait():
            raise RuntimeError("Grading sandbox cleanup failed")
        if proc.returncode is None:
            proc.kill()
        await proc.stdout.read()
        await proc.wait()


async def examples(image, result):
    tests = TASKS[result["task"]].examples
    passed = await grade(image, result["source"], tests)
    return {"version": result["version"], "passed": passed, "total": len(tests)}
