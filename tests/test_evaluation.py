"""Stage 6: no live inference. Integration tests need disposable MySQL and Docker."""

import asyncio
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from smat import waits
from smat.controller import Controller, Fenced, lock
from smat.db import migrate, transaction
from smat.evaluation.__main__ import create
from smat.evaluation.grading import HIDDEN, compare, grade
from smat.evaluation.report import materialize, metrics, report, scores
from smat.evaluation.script import Script, update
from smat.evaluation.tasks import TASKS, git, initialize
from smat.evaluation.workspace import history
from smat.supervisor import DockerRuntime, docker, supervise

ROOT = Path(__file__).resolve().parents[1]
COPILOT = os.getenv("SMAT_TEST_COPILOT") == "1"


class Fixtures(unittest.TestCase):
    def test_reproducible_clean_git_and_explicit_published_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, task in TASKS.items():
                repo = Path(tmp) / name
                revision = initialize(repo, task)
                self.assertEqual(
                    revision, initialize(Path(tmp) / (name + "-again"), task)
                )
                self.assertEqual(
                    git(repo, "ls-tree", "--name-only", "HEAD").splitlines(),
                    ["README.md", "solution.py"],
                )
                source = update(task.starter, name, [0, 1])
                commit = materialize(
                    repo,
                    revision,
                    "integration",
                    [{"author": "A", "version": 1, "source": source}],
                )
                self.assertEqual(git(repo, "rev-parse", commit + "^"), revision)
                self.assertEqual(
                    git(repo, "show", "integration:solution.py"), source.strip()
                )
                self.assertEqual(
                    git(repo, "show", "main:solution.py"), task.starter.strip()
                )

    def test_union_is_not_an_integrated_score(self):
        attempts = [{"passed": [0, 2]}, {"passed": [1, 2, 3]}]
        self.assertEqual(
            scores(attempts, True),
            {"integrated_passes": 2, "independent_union_passes": 4},
        )
        self.assertIsNone(scores(attempts[:1], False)["independent_union_passes"])
        cases = [("name", None, 1)]
        for raw in (b"[true]", b"wrong", b"[1,1]", b"\xff"):
            self.assertEqual(compare(raw, cases), [])

    def test_active_time_excludes_wait_and_cleanup(self):
        events = [
            ("a", 1, "ready", "active"),
            ("b", 3, "ready", "active"),
            ("a", 4, "wait", "ok"),
            ("b", 6, "wake", "STALE_WAIT"),
            ("b", 7, "retire", "ok"),
            ("a", 8, "ready", "active"),
            ("a", 9, "push", "PUSH_CONFLICT"),
            (None, 10, "stop", "turn_complete"),
            (None, 13, "cleanup", "stopped"),
        ]
        data = metrics(
            {
                "events": [
                    {"member_id": m, "action": a, "outcome": o, "at_ms": t}
                    for m, t, a, o in events
                ],
                "created_ms": 0,
                "model_calls": 0,
                "members": [],
                "waits": [],
                "stop_reason": "turn_complete",
                "budget": {},
            }
        )
        self.assertEqual(data["active_agent_ms"], 9)
        self.assertEqual(data["wall_ms"], 13)
        self.assertEqual(data["conflicts"], 1)
        self.assertEqual(data["failed_transitions"], 1)

    @unittest.skipUnless(COPILOT, "Requires Docker worker image")
    def test_real_grader_rejects_invalid_and_oversized_outputs(self):
        async def check():
            image = "smat-worker:1.0.129"
            for name, task in TASKS.items():
                cases = HIDDEN[name]
                self.assertEqual(await grade(image, task.starter, cases), [])
                self.assertEqual(
                    await grade(image, update(task.starter, name, [0, 1]), cases),
                    list(range(len(cases))),
                )
            for source in ("def broken", 'print("x" * 1000000)'):
                self.assertEqual(await grade(image, source, cases), [])

        asyncio.run(check())


class KillAfterRecruit(Controller):
    def tool(self, run, token, name, *args, **kwargs):
        reply = super().tool(run, token, name, *args, **kwargs)
        if name == "recruit" and "result" in reply:
            os.kill(os.getpid(), signal.SIGKILL)
        return reply


class WakeRace(Controller):
    """Advance to the exact deadline when C submits wake; contend on the real run lock."""

    def __init__(self):
        super().__init__()
        self.raced = False

    def tool(self, run, token, name, *args, **kwargs):
        if name != "wake":
            return super().tool(run, token, name, *args, **kwargs)
        due = self.export(run)["waits"][0]["due_at"]
        real = self.clock
        offset = due - real()
        self.clock = lambda: real() + offset
        barrier = threading.Barrier(2, timeout=5)

        def timer():
            barrier.wait()
            with transaction() as cur:
                lock(cur, run)
                waits.due(cur, run, self.clock())

        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(timer)
            barrier.wait()
            reply = super().tool(run, token, name, *args, **kwargs)
            future.result()
            self.raced = True
            return reply


@unittest.skipUnless(os.getenv("SMAT_TEST_MYSQL") == "1", "Requires disposable MySQL")
class Evaluation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        migrate()

    def team(self, variant):
        self.c = Controller()
        run = self.c.create(
            "test",
            "rev",
            "fake",
            "scripted",
            initial=2,
            concurrent=2,
            cumulative=3,
            evaluation={"variant": variant, "task": "parallel"} if variant else None,
        )
        self.addCleanup(self.c.stopped, run)
        self.addCleanup(self.c.stop, run)
        leases = []
        for _ in range(2):
            lease = self.c.launch(run)
            self.c.ready(lease, "cid", "sid")
            leases.append(lease)
        return leases

    def call(self, lease, name, key=None, **args):
        return self.c.tool(lease.run, lease.token, name, key or uuid4().hex, args)

    def test_concurrent_publication_replay_and_retirement(self):
        a, b = self.team("smat")
        keys = [uuid4().hex for _ in (a, b)]

        def push(i):
            return self.call(
                [a, b][i], "push", keys[i], version=0, source="answer " + str(i)
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(push, [0, 1]))
        self.assertEqual(sum("result" in reply for reply in replies), 1)
        self.assertEqual([push(0), push(1)], replies)
        self.assertEqual(len(history(a.run, "integration")), 1)
        self.assertEqual(
            self.call(b, "check", version=0)["error"]["code"], "STALE_VERSION"
        )
        self.assertEqual(
            self.call(b, "push", version=1, source="x" * 8193)["error"]["code"],
            "INVALID_REQUEST",
        )
        self.call(a, "retire")
        self.c.retired(a)
        with self.assertRaises(Fenced):
            self.call(a, "push", version=1, source="late")
        self.assertEqual(self.call(b, "fetch")["result"]["version"], 1)
        self.assertEqual(metrics(self.c.export(a.run))["conflicts"], 1)

    def test_baselines_are_enforced_by_the_controller(self):
        a, b = self.team("independent")
        self.call(a, "push", version=0, source="private")
        self.assertEqual(self.call(b, "fetch")["result"]["version"], 0)
        for name in ("members", "send", "wake", "post", "search", "recruit"):
            self.assertEqual(self.call(a, name)["error"]["code"], "DISABLED")
        a, b = self.team("fixed")
        self.assertEqual(self.call(a, "recruit")["error"]["code"], "DISABLED")
        a, b = self.team(None)
        self.assertEqual(self.call(a, "fetch")["error"]["code"], "UNAVAILABLE")
        a, b = self.team("append")
        self.call(a, "post", type="CLAIM", text="stale")
        for name in ("edit", "delete"):
            self.assertEqual(self.call(b, name)["error"]["code"], "DISABLED")
        self.call(a, "retire")
        self.c.retired(a)
        self.assertEqual(
            self.call(b, "search", types=["CLAIM"])["result"]["notes"][0]["text"],
            "stale",
        )
        self.assertEqual(metrics(self.c.export(a.run))["stale_claim_hits"], 1)

    @unittest.skipUnless(COPILOT, "Requires Docker and Node")
    def test_opening_demo_and_restart_at_recruit_with_wake_race(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(
                os.environ,
                SMAT_RECEIPTS_DIR=tmp + "/receipts",
                SMAT_ARCHIVES_DIR=tmp + "/archives",
            ),
        ):
            for crash in (False, True):
                with self.subTest(crash=crash):
                    repo = Path(tmp) / str(crash)
                    c = WakeRace() if crash else Controller()
                    provider = Script("parallel", "smat")
                    run, rt = create(c, repo, "parallel", "smat", provider, 1)
                    if crash:
                        killed = subprocess.run(
                            [sys.executable, "-m", "test_evaluation", run, str(repo)],
                            check=False,
                            cwd=ROOT,
                            env={**os.environ, "PYTHONPATH": str(ROOT / "tests")},
                            timeout=50,
                            stderr=subprocess.DEVNULL,
                        )
                        self.assertEqual(killed.returncode, -signal.SIGKILL)
                        old = c.export(run)["members"]
                        self.assertEqual(len(old), 2)
                    row = asyncio.run(supervise(c, run, rt, provider, recover=crash))
                    self.assertEqual(row["stop_reason"], "turn_complete")
                    a, b, peer = row["members"]
                    self.assertEqual(
                        [m["state"] for m in row["members"]], ["retired"] * 3
                    )
                    self.assertEqual(
                        (b["recruiter"], peer["recruiter"]),
                        (a["member_id"], b["member_id"]),
                    )
                    if crash:
                        self.assertTrue(c.raced)
                        self.assertEqual(
                            (a["session_id"], b["member_id"]),
                            (old[0]["session_id"], old[1]["member_id"]),
                        )
                    events = row["events"]
                    actions = [e["action"] for e in events]
                    for name, count in [
                        ("launch", 3),
                        ("recruit", 2),
                        ("push", 2),
                        ("edit", 1),
                        ("delete", 1),
                        ("wait", 1),
                        ("wake_cause", 1),
                        ("resume", 1),
                        ("check", 2),
                    ]:
                        self.assertEqual(actions.count(name), count, name)
                    self.assertFalse(
                        any(
                            e["member_id"] == a["member_id"] and e["action"] == "model"
                            for e in events[
                                actions.index("wait") : actions.index("resume")
                            ]
                        )
                    )
                    self.assertEqual(
                        sum(
                            e["action"] == "delivered" and e["outcome"] == "dm"
                            for e in events
                        ),
                        1,
                    )
                    self.assertEqual(row["counts"]["pending"], 0)
                    self.assertEqual(
                        [n["type"] for n in row["notes"]],
                        ["SUGGESTION", "PATCH_SUMMARY"],
                    )
                    summary = asyncio.run(report(row, repo, rt.image))
                    self.assertEqual(summary["integrated_passes"], 8)
                    self.assertEqual(summary["stale_claim_hits"], 0)
                    self.assertNotIn("INTEGRATED_OK", json.dumps(summary))
                    self.assertFalse(
                        docker("ps", "-aq", "--filter", "label=smat.run=" + run)
                    )
                    self.assertFalse(
                        docker(
                            "volume", "ls", "-q", "--filter", "label=smat.run=" + run
                        )
                    )


if __name__ == "__main__":
    run, repo = sys.argv[1:]
    rt = DockerRuntime(Path(repo), git(repo, "rev-parse", "HEAD"))
    asyncio.run(supervise(KillAfterRecruit(), run, rt, Script("parallel", "smat")))
