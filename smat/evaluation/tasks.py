"""Public task specifications. Only these files enter the starting repository."""

import json
import os
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class Task:
    spec: str
    starter: str
    examples: tuple

    @property
    def goal(self):
        return (
            self.spec
            + "\nExamples [function, input, expected]: "
            + json.dumps(self.examples)
            + "\nUse fetch for solution.py, push the complete source against its version, "
            "fetch and merge manually on conflict, and check the published version. "
            "Only the final published file is graded. Use pure Python, no I/O."
        )


TASKS = {
    "parallel": Task(
        "Implement two independent functions. ranges(values) sorts distinct integers and "
        "returns maximal consecutive runs as [low, high] pairs. counts(words) counts nonempty "
        "words after stripping whitespace and casefolding, returning a dictionary.",
        "def ranges(values):\n    pass\n\ndef counts(words):\n    pass\n",
        (
            ("ranges", [3, 1, 2, 2, 7], [[1, 3], [7, 7]]),
            ("counts", [" X", "x", ""], {"x": 2}),
        ),
    ),
    "sequential": Task(
        "Implement a stateful ledger. step(balance, command) returns the next nonnegative "
        "integer balance. Commands are 'add N' or 'take N' with nonnegative decimal N. "
        "Ignore overdrafts. ledger(commands) starts at zero, uses step, and returns the balance "
        "after each command. 'undo' removes the most recent successful non-undo command, "
        "including zero amounts. Ignore undo with no history. Inputs are well formed.",
        "def step(balance, command):\n    pass\n\ndef ledger(commands):\n    pass\n",
        (("ledger", ["add 5", "take 6", "undo"], [5, 5, 0]),),
    ),
}


def git(repo, *args, data=None):
    # Ignore user templates, filters, hooks, signing and identity configuration.
    env = {
        "PATH": os.environ["PATH"],
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z",
        "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z",
    }
    return subprocess.check_output(
        [
            "git",
            "-C",
            repo,
            "-c",
            "user.name=SMAT",
            "-c",
            "user.email=eval@example.invalid",
            "-c",
            "core.hooksPath=/dev/null",
            *args,
        ],
        input=data,
        env=env,
        text=True,
        timeout=10,
    ).strip()


def initialize(repo, task):
    repo.mkdir(mode=0o700)
    git(
        repo,
        "init",
        "-q",
        "--template=",
        "--initial-branch=main",
        "--object-format=sha1",
    )
    (repo / "solution.py").write_text(task.starter)
    (repo / "README.md").write_text(task.goal + "\n")
    git(repo, "add", "README.md", "solution.py")
    git(repo, "commit", "-qm", "test: initialize coding fixture")
    return git(repo, "rev-parse", "HEAD")
