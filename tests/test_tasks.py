"""Stage 9: real Git and disposable MySQL. No host checkout or credentials."""

import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from smat import operator, tasks
from smat.controller import Controller, Fenced
from smat.db import migrate, transaction
from smat.direct import Profile
from smat.workspaces import Task, git, read

PROFILE = Profile("sha256:" + "a" * 64, "scripted")
SOURCE = "https://arxiv.org/abs/2612.34628v1"
REPORT = {
    "name": "report.md",
    "expected_version": 0,
    "text": "First\n",
    "sources": [SOURCE],
}


class Fixture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home, self.work = Path(tmp.name) / "home", Path(tmp.name) / "work"
        self.home.mkdir()
        self.work.mkdir()

    def init(self):
        git(self.work, "init", "-b", "main")
        (self.work / "a").write_text("base\n")
        git(self.work, "add", "a")
        git(self.work, "commit", "-m", "base")
        (self.work / "a").write_text("staged")
        git(self.work, "add", "a")
        (self.work / "a").write_text("dirty")
        (self.work / "untracked").write_text("private")


class Workspace(Fixture):
    def test_mount_and_path_validation(self):
        (self.work / "note").write_text("test")
        (self.work / "alias").symlink_to(self.home)
        os.mkfifo(self.work / "pipe")
        for path in [
            "../note",
            "/note",
            "./note",
            "note/../note",
            "alias",
            "pipe",
            ".git/HEAD",
            "note\\tail",
            "alias/anything",
        ]:
            with self.subTest(path=path), self.assertRaises((OSError, ValueError)):
                read(self.work, path)
        self.assertEqual(read(self.work, "note"), {"text": "test"})
        with self.assertRaises(ValueError):
            Task.new(self.work, self.work)
        (self.work / ".git").write_text("gitdir: /host/not-mounted")
        for kind in ("auto", "git", "output", "directory"):
            with self.assertRaises(ValueError):
                Task.new(self.work, self.home, kind)

    def test_git_without_host_metadata_and_clean_import(self):
        self.init()
        with self.assertRaises(ValueError):
            Task.new(self.work, self.home, output=True)
        task = Task.new(self.work, self.home)
        task.checkout("a")
        task.checkout("b")
        self.assertEqual(git(task.repo, "remote"), "")
        for m in "ab":
            self.assertEqual(
                git(task.member(m), "branch", "--show-current"), "peer/" + m
            )
            self.assertEqual((task.member(m) / "a").read_text(), "base\n")
            self.assertFalse((task.member(m) / "untracked").exists())
        with self.assertRaises(ValueError):
            task.checkout("missing", restore=True)
        git(self.work, "commit", "-m", "other")
        with self.assertRaisesRegex(ValueError, "revision changed"):
            task.validate()

    def test_changed_mount(self):
        task = Task.new(self.work, self.home)
        self.work.rename(self.home.parent / "old")
        self.work.mkdir()
        with self.assertRaisesRegex(ValueError, "Workspace"):
            task.validate()

    def test_reports_validate(self):
        for change in [
            {"name": "../report"},
            {"name": ".env"},
            {"sources": ["file:///home"]},
            {"sources": ["https://secret@example.com"]},
            {"text": "a" * 17000},
        ]:
            with self.assertRaises(ValueError):
                tasks.Publish.model_validate(REPORT | change)


@unittest.skipUnless(os.getenv("SMAT_TEST_MYSQL") == "1", "Requires disposable MySQL")
class TaskRuns(Fixture):
    @classmethod
    def setUpClass(cls):
        migrate()

    def start(self, task, n=1, goal="objective", approval=None):
        self.task = task
        self.c = Controller()
        self.run = self.c.create(
            goal,
            task.revision,
            PROFILE.name,
            PROFILE.provider,
            task=task,
            approval=approval,
            initial=n,
            concurrent=n,
            cumulative=n,
        )
        team = []
        for _ in range(n):
            m = self.c.launch(self.run)
            task.checkout(m.member)
            self.c.ready(m, "process-" + uuid4().hex, str(uuid4()))
            d = self.c.claim(m)
            self.prompt = d.text
            self.c.acknowledge(m, d)
            team.append(m)
        return team

    def call(self, m, tool, args=None, rid=None):
        return self.c.tool(self.run, m.token, tool, rid or uuid4().hex, args or {})

    def end(self):
        self.c.stop(self.run)
        self.c.stopped(self.run)
        return self.c.export(self.run)

    def test_blocked_peer_requires_answer_not_a_grant(self):
        a, b = self.start(
            Task.new(self.work, self.home, access="review"),
            2,
            goal="One report. No edits.",
            approval="never",
        )
        self.assertEqual(self.c.export(self.run)["task"]["approval"], "never")
        self.assertIn("One report", self.prompt)
        rid = uuid4().hex
        args = {"category": "question", "text": "Which format?"}
        ask = self.call(a, "report", args, rid)
        self.assertEqual(self.call(a, "report", args, rid), ask)
        self.assertFalse(self.c.finish_if_idle(self.run, "success"))
        summary = operator.summary(self.c.export(self.run))
        self.assertEqual(summary["outcome"], "decision_required")
        self.assertEqual(len(summary["questions"]), 1)
        q = ask["result"]["report_id"]
        operator.steer(self.c, self.run, "Edit and publish", q)
        with self.assertRaises(ValueError):
            operator.steer(self.c, self.run, "Again", q)
        self.assertIsNone(self.c.claim(b))
        d = self.c.claim(a)
        self.assertIn("no permission changes", d.text)
        self.assertFalse(self.c.finish_if_idle(self.run, "queued"))
        self.c.acknowledge(a, d)
        self.assertIn("error", self.call(a, "commit", {}))
        self.call(a, "report", {"category": "verification", "text": "Local check"})
        self.assertTrue(self.c.finish_if_idle(self.run, "done"))
        summary = operator.summary(self.c.export(self.run))
        self.assertEqual(summary["questions"], [])
        self.assertEqual(summary["peer_verification"], ["Local check"])
        self.assertEqual(summary["access"], "review")

    def test_stop_with_pending_question_is_not_success(self):
        (a,) = self.start(Task.new(self.work, self.home))
        self.call(a, "report", {"category": "question", "text": "Proceed?"})
        report = operator.summary(self.end())
        self.assertEqual(report["state"], "stopped")
        self.assertEqual(report["outcome"], "decision_required")
        with self.assertRaises(ValueError):
            operator.steer(self.c, self.run, "too late")

    def test_steering_broadcast(self):
        team = self.start(Task.new(self.work, self.home), 2)
        self.assertEqual(operator.steer(self.c, self.run, "Focus on docs")["queued"], 2)
        for peer in team:
            self.assertIn("Focus on docs", self.c.claim(peer).text)
        self.end()

    def test_continue_current_not_private(self):
        a, b = self.start(Task.new(self.work, self.home, output=True), 2)
        self.call(a, "send", {"member_id": b.member, "text": "PRIVATE_DM"})
        self.call(a, "post", {"type": "CLAIM", "text": "stale"})
        old = self.call(a, "post", {"type": "FACT", "text": "old"})["result"]
        self.call(
            a,
            "edit",
            {"expected_version": 1, "note_id": old["note_id"], "text": "current"},
        )
        gone = self.call(a, "post", {"type": "FACT", "text": "deleted"})["result"]
        self.call(b, "delete", {"expected_version": 1, "note_id": gone["note_id"]})
        self.assertIn("result", self.call(a, "publish", REPORT))
        self.assertIn("error", self.call(b, "publish", REPORT))
        with self.assertRaises(ValueError):
            Task.reopen(self.work, self.home, self.c.export(self.run), continuing=True)
        prev = self.end()
        next_task = Task.reopen(self.work, self.home, prev, continuing=True)
        (n,) = self.start(next_task, goal="Revise")
        self.assertNotIn(n.member, [a.member, b.member])
        with self.assertRaises(Fenced):
            self.call(a, "members")
        self.assertIn("objective", self.prompt)
        self.assertIn("Revise", self.prompt)
        self.assertIsNone(self.c.claim(n))
        self.assertNotIn("PRIVATE_DM", self.prompt)
        notes = self.call(n, "search", {"types": ["FACT", "CLAIM"]})["result"]["notes"]
        self.assertEqual([x["text"] for x in notes], ["current"])
        self.assertEqual(notes[0]["version"], 2)
        self.assertIsNone(notes[0]["author"])
        self.assertIn(
            "result",
            self.call(
                n,
                "edit",
                {"expected_version": 2, "note_id": old["note_id"], "text": "updated"},
            ),
        )
        one = self.call(n, "artifacts", {"name": "report.md"})["result"]
        self.assertEqual(one["sources"], [SOURCE])
        self.assertEqual(one["text"], REPORT["text"])
        self.assertEqual(
            self.call(n, "publish", REPORT | {"text": "Second", "expected_version": 1})[
                "result"
            ]["version"],
            2,
        )
        self.assertEqual(
            self.call(n, "publish", REPORT)["error"]["code"], "VERSION_CONFLICT"
        )
        self.assertEqual(
            self.call(n, "artifacts")["result"]["artifacts"][0]["version"], 2
        )
        self.assertEqual([p.read_text() for p in self.work.iterdir()], [REPORT["text"]])
        current = self.end()
        self.assertNotIn("PRIVATE_DM", json.dumps(current))
        self.assertFalse(current["task"]["allow_output"])
        self.assertEqual(current["counts"]["admitted"], 1)
        self.assertEqual(self.c.export(prev["run_id"]), prev)
        with transaction() as cur:
            cur.execute(
                "SELECT content FROM revisions WHERE run_id=%s AND note_id=%s ORDER BY version",
                (prev["run_id"], old["note_id"]),
            )
            self.assertEqual([r["content"] for r in cur.fetchall()], ["old", "current"])
        with self.assertRaisesRegex(ValueError, "Already continued"):
            self.start(next_task)

    def test_serialize_continuations(self):
        self.start(Task.new(self.work, self.home))
        new = Task.reopen(self.work, self.home, self.end(), continuing=True)

        def cont(_):
            try:
                return Controller().create(
                    "next", new.revision, PROFILE.name, PROFILE.provider, task=new
                )
            except ValueError:
                return None

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(bool(v) for v in pool.map(cont, range(2))), 1)

    def test_output_conflict_and_repair(self):
        (a,) = self.start(Task.new(self.work, self.home, "output", True))
        self.assertEqual(self.call(a, "files")["error"]["code"], "UNAVAILABLE")
        f = self.work / tasks.filename(self.task.id, REPORT["name"], 1)
        f.write_text("unrelated")
        self.assertEqual(
            self.call(a, "publish", REPORT)["error"]["code"], "OUTPUT_CONFLICT"
        )
        self.assertEqual(f.read_text(), "unrelated")
        f.unlink()
        rid = uuid4().hex
        with (
            patch.object(Task, "project", side_effect=OSError),
        ):
            self.assertEqual(
                self.call(a, "publish", REPORT, rid)["error"]["code"],
                "PROJECTION_PENDING",
            )
        self.assertFalse(f.exists())
        self.task.repair(self.run)
        self.assertEqual(self.call(a, "publish", REPORT, rid)["result"]["version"], 1)
        self.assertEqual(f.read_text(), REPORT["text"])
        f.write_text("operator")
        with self.assertRaisesRegex(ValueError, "conflict"):
            self.task.repair(self.run)
        self.assertEqual(f.read_text(), "operator")
        self.end()

    def test_reader_invalidations(self):
        a, b, c = self.start(Task.new(self.work, self.home), 3)
        nid = self.call(a, "post", {"type": "FACT", "text": "read"})["result"][
            "note_id"
        ]
        for i, tool in enumerate(["edit", "delete"], 1):
            self.call(b, "search", {"note_id": nid})
            args = {"note_id": nid, "expected_version": i}
            if i == 1:
                args["text"] = "updated"
            key = uuid4().hex
            self.call(a, tool, args, key)
            self.call(a, tool, args, key)
            msg = self.c.claim(b)
            self.assertEqual(msg.kind, "board_changed")
            self.assertIn(nid, msg.text)
            self.assertNotIn("updated", msg.text)
            self.c.acknowledge(b, msg)
            for m in (a, b, c):
                self.assertIsNone(self.c.claim(m))
        self.end()

    def test_fence_during_preparation(self):
        (a,) = self.start(Task.new(self.work, self.home))

        def pause(*args, **kwargs):
            self.c.pause(self.run)
            return {"result": {}}

        with (
            patch.object(Task, "prepare", side_effect=pause),
            self.assertRaises(Fenced),
        ):
            self.call(a, "publish", REPORT)
        self.assertFalse(self.end()["task"]["artifacts"])

    def test_stack_work_before_integration_and_resolve_conflicts(self):
        self.init()
        a, b, c, d = self.start(Task.new(self.work, self.home), 4)
        t = self.task

        def commit(peer, head, **files):
            return self.call(
                peer,
                "commit",
                {
                    "expected_head": head,
                    "message": "feat: update example",
                    "files": [
                        {"path": path, "text": text} for path, text in files.items()
                    ],
                },
            )["result"]

        first = commit(a, t.revision, a="one", independent="left")
        self.assertIn("error", self.call(b, "base_on", {"commit": "0" * 40}))
        scratch = t.member(b.member) / "scratch"
        scratch.write_text("unsaved")
        self.assertEqual(self.call(b, "base_on", first)["error"]["code"], "DIRTY")
        scratch.unlink()
        key = uuid4().hex
        self.assertEqual(self.call(b, "base_on", first, key)["result"], first)
        self.assertEqual((t.member(b.member) / "a").read_text(), "one")
        self.assertEqual(git(t.repo, "rev-parse", "integration"), t.revision)
        stacked = commit(b, first["commit"], tests="covers one")
        self.assertEqual(
            git(t.repo, "rev-parse", stacked["commit"] + "^"), first["commit"]
        )
        self.assertEqual(self.call(b, "base_on", first, key)["result"], first)
        self.assertIn("error", self.call(b, "base_on", first))
        self.assertEqual(
            git(t.member(b.member), "rev-parse", "HEAD"), stacked["commit"]
        )
        other = commit(c, t.revision, a="two", unrelated="right")
        before = self.call(a, "integrate", first)["result"]["integrated"]
        error = self.call(c, "integrate", other)["error"]
        self.assertEqual(error["paths"], ["a"])
        self.assertEqual(error["expected_integration"], before)
        fix = other | {"resolutions": [{"path": "a", "text": "one and two"}]}
        self.assertIn("error", self.call(c, "integrate", fix))
        current = self.call(b, "integrate", stacked)["result"]["integrated"]
        self.assertEqual(
            self.call(c, "integrate", fix | {"expected_integration": before})["error"][
                "code"
            ],
            "VERSION_CONFLICT",
        )
        fix["expected_integration"] = current
        wrong = fix | {"resolutions": [{"path": "tests", "text": "wrong"}]}
        self.assertEqual(
            self.call(c, "integrate", wrong)["error"]["code"], "INVALID_REQUEST"
        )
        self.assertEqual(git(t.repo, "rev-parse", "integration"), current)
        key = uuid4().hex
        result = self.call(c, "integrate", fix, key)
        self.assertEqual(result, self.call(c, "integrate", fix, key))
        merged = result["result"]["integrated"]
        self.assertEqual(
            git(t.repo, "show", "-s", "--format=%P", merged),
            current + " " + other["commit"],
        )
        for path, value in [
            ("a", "one and two"),
            ("independent", "left"),
            ("unrelated", "right"),
            ("tests", "covers one"),
        ]:
            self.assertEqual(git(t.repo, "show", "integration:" + path), value)
        self.assertEqual((t.member(c.member) / "a").read_text(), "two")
        self.assertIn("result", self.call(d, "base_on", {"commit": merged}))
        self.assertEqual((t.member(d.member) / "a").read_text(), "one and two")
        self.assertEqual((self.work / "a").read_text(), "dirty")
        self.end()

    def test_integrate_restart_and_conflict(self):
        self.init()
        original = git(self.work, "status", "--porcelain")
        a, b, c = self.start(Task.new(self.work, self.home), 3)
        t = self.task
        self.assertEqual(
            self.call(a, "files", {"path": "a"})["result"]["text"], "base\n"
        )
        self.assertEqual(self.call(b, "files")["result"]["entries"], ["a"])

        def commit(m, path, text):
            return self.call(
                m,
                "commit",
                {
                    "files": [{"path": path, "text": text}],
                    "expected_head": t.revision,
                    "message": "change",
                },
            )

        for invalid in ["../file", "/abs", ".git/config", "a/b"]:
            self.assertIn("error", commit(c, invalid, "no"))
        first = commit(a, "a", "first")["result"]
        second = commit(b, "src/b", "second")["result"]
        conflict = commit(c, "a", "other")["result"]
        self.assertIn("error", commit(a, "a", "stale"))
        self.call(a, "integrate", first)
        old = git(t.repo, "rev-parse", "integration")
        rid = uuid4().hex
        with (
            patch.object(Task, "project", side_effect=OSError),
        ):
            self.assertEqual(
                self.call(b, "integrate", second, rid)["error"]["code"],
                "PROJECTION_PENDING",
            )
        self.assertEqual(old, git(t.repo, "rev-parse", "integration"))
        self.c = Controller()
        self.c.task = Task.reopen(self.work, self.home, self.c.export(self.run))
        self.c.task_run = self.run
        self.c.task.repair(self.run)
        new = self.call(b, "integrate", second, rid)["result"]["integrated"]
        self.assertNotEqual(new, old)
        self.assertEqual(git(t.repo, "rev-parse", "integration"), new)
        self.assertEqual(git(t.repo, "show", "integration:src/b"), "second")
        self.assertEqual(git(t.repo, "show", "integration:a"), "first")
        self.assertEqual(
            self.call(c, "integrate", conflict)["error"]["code"], "MERGE_CONFLICT"
        )
        self.assertEqual(git(t.repo, "rev-parse", "integration"), new)
        self.assertEqual((t.member(c.member) / "a").read_text(), "other")
        (t.member(c.member) / "scratch").write_text("draft")
        self.call(c, "retire")
        self.c.retired(c)
        self.assertEqual((t.member(c.member) / "scratch").read_text(), "draft")
        self.assertEqual(git(self.work, "status", "--porcelain"), original)
        self.assertEqual((self.work / "a").read_text(), "dirty")
        self.assertEqual(git(self.work, "show", ":a"), "staged")
        current = self.end()
        (d,) = self.start(Task.reopen(self.work, self.home, current, continuing=True))
        self.assertEqual(git(t.member(d.member), "rev-parse", "HEAD"), new)
        self.assertEqual(
            self.call(d, "files", {"path": "src/b"})["result"]["text"], "second"
        )
        self.end()
