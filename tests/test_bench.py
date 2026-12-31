"""Shared workspace mechanics; opt-in disposable Docker jobs, never inference."""

import json
import os
import socketserver
import threading
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

import test_tasks

from smat import bench, jobs, publication
from smat.acquisition import Acquisition, Origins
from smat.db import migrate
from smat.runner import host
from smat.workspaces import Task, git


class Boundary(test_tasks.Fixture):
    def test_untrusted_capture(self):
        task = Task.new(self.work, self.home)
        for files in (
            {"../outside": ["100644", ""]},
            {".git/config": ["100644", ""]},
            {"link": ["120000", "Lw=="]},
            {"a": ["100644", ""], "a/b": ["100644", ""]},
            {"a": ["160000", ""]},
        ):
            with self.assertRaises(ValueError):
                bench.import_files(task, files)
        with (
            patch("smat.jobs.SOCKET", str(self.home / "missing")),
            self.assertRaises(ValueError),
        ):
            jobs.identify()


@unittest.skipUnless(os.getenv("SMAT_TEST_MYSQL") == "1", "Requires disposable MySQL")
class Workbench(test_tasks.Fixture):
    start = test_tasks.TaskRuns.start
    call = test_tasks.TaskRuns.call
    end = test_tasks.TaskRuns.end

    @classmethod
    def setUpClass(cls):
        migrate()

    def result(self, peer, name, **args):
        reply = self.call(peer, name, args)
        self.assertIn("result", reply, reply)
        return reply["result"]

    def test_shared_recovery_conflict_and_directory(self):
        (self.work / "sample").write_text("initial\n")
        a, b = self.start(Task.new(self.work, self.home), 2)
        self.assertNotIn("execute", self.task.tools)
        for name in ("execute", "lookup", "job", "save"):
            self.assertEqual(self.call(a, name)["error"]["code"], "DENIED")
        view = self.result(a, "view", path="sample")
        update = {
            "version": view["version"],
            "edits": [
                {"path": "sample", "replace": "initial", "text": "draft"},
                {"path": "new", "text": "new"},
                {"path": "new", "rename": "b"},
            ],
        }
        key = uuid4().hex
        change = self.call(b, "amend", update, key)
        self.assertIn("result", change, change)
        self.assertEqual(change, self.call(b, "amend", update, key))
        self.assertEqual(
            self.call(a, "amend", update)["error"]["code"], "VERSION_CONFLICT"
        )
        self.assertIn("sample:1:draft", self.result(a, "view", search="draft")["text"])
        self.assertEqual(
            self.result(a, "view", space="mine", path="sample")["text"], "initial\n"
        )
        saved = self.c.export(self.run)
        self.c.task = Task.reopen(self.work, self.home, saved)
        self.c.task.repair(self.run)
        self.assertIn("+draft", self.result(a, "view", diff=True)["text"])
        self.assertEqual((self.work / "sample").read_text(), "initial\n")
        next_task = Task.reopen(
            self.work, self.home, self.end(), continuing=True, access="review"
        )
        (a,) = self.start(next_task)
        self.assertEqual(self.result(a, "view", path="sample")["text"], "draft\n")
        self.assertEqual(self.call(a, "amend", update)["error"]["code"], "DENIED")
        self.end()

    def test_public_is_not_shell_and_review_is_not_edit(self):
        self.init()
        (a,) = self.start(
            Task.new(self.work, self.home, network="public", access="review")
        )
        for name in ["execute", "save", "amend", "commit", "integrate", "base_on"]:
            self.assertEqual(self.call(a, name)["error"]["code"], "DENIED")
        with patch("smat.sources.web", return_value={"content": "example"}) as web:
            doc = self.result(a, "lookup", url="https://docs.example.org/")
            self.assertEqual(doc["untrusted_text"], "example")
            web.assert_called_once()
        self.end()

    def test_lookup_policy_across_peers_recovery_and_continuation(self):
        filters = Acquisition(
            documents=Origins(policy="custom", allow=["docs.example.org"])
        )
        a, b = self.start(
            Task.new(self.work, self.home, network="public", acquisition=filters), 2
        )
        saved = self.c.export(self.run)
        self.assertEqual(
            saved["task"]["workbench"]["destinations"]["documents"], ["docs.example.org"]
        )
        self.c.task = Task.reopen(self.work, self.home, saved)
        self.assertEqual(self.c.task.acquisition, filters)
        with patch("smat.sources._get") as fetch:
            for peer in (a, b):
                reply = self.call(peer, "lookup", {"url": "https://docs.github.com/"})
                self.assertEqual(reply["error"]["code"], "ORIGIN_DENIED")
                self.assertFalse(reply["error"]["retryable"])
            fetch.assert_not_called()
        with patch("smat.sources._get", return_value=b"ok"):
            data = self.result(b, "lookup", url="https://DOCS.example.org/")
            self.assertEqual(data["untrusted_text"], "ok")
        task = Task.reopen(
            self.work,
            self.home,
            self.end(),
            continuing=True,
            network="public",
            acquisition=Acquisition(documents=Origins(policy="offline")),
        )
        (peer,) = self.start(task)
        self.assertNotIn("lookup", task.tools)
        self.assertNotIn("Use lookup", self.prompt)
        self.assertEqual(self.call(peer, "lookup")["error"]["code"], "DENIED")
        self.end()

    def test_dirty_draft_survives_parallel_integration(self):
        self.init()
        a, b = self.start(Task.new(self.work, self.home, layout="mine"), 2)
        initial = self.result(a, "view")
        for peer, space, text in [(a, "shared", "one"), (b, "mine", "two")]:
            self.result(
                peer,
                "amend",
                version=initial["version"],
                space=space,
                edits=[{"path": "a", "text": text}],
            )

        def save(peer, space):
            view = self.result(peer, "view", space=space)
            return self.result(
                peer,
                "save",
                version=view["version"],
                space=space,
                message="fix: update example",
            )["head"]

        tip = save(b, "mine")
        self.result(b, "integrate", commit=tip)
        self.assertEqual(
            self.result(a, "view", path="a", space="shared")["text"], "one"
        )
        tip = save(a, "shared")
        conflict = self.call(a, "integrate", {"commit": tip})["error"]
        self.assertEqual(conflict["code"], "MERGE_CONFLICT")
        self.result(
            a,
            "integrate",
            commit=tip,
            expected_integration=conflict["expected_integration"],
            resolutions=[{"path": "a", "text": "both"}],
        )
        self.assertEqual(
            self.result(a, "view", path="a", space="shared")["text"], "both"
        )
        self.end()

    def test_unrelated_integration_cannot_displace_saved_shared_work(self):
        self.init()
        a, b = self.start(Task.new(self.work, self.home), 2)
        initial = self.result(a, "view")
        updated = self.result(
            a,
            "amend",
            version=initial["version"],
            edits=[{"path": "draft", "text": "pending"}],
        )
        tip = self.result(
            a, "save", version=updated["version"], message="feat: pending work"
        )["head"]
        other = self.result(
            b,
            "commit",
            expected_head=initial["head"],
            files=[{"path": "other", "text": "independent"}],
            message="fix: unrelated work",
        )["commit"]
        self.result(b, "integrate", commit=other)
        self.assertEqual(self.result(b, "view", path="draft")["head"], tip)
        self.result(a, "integrate", commit=tip)
        self.assertEqual(self.result(b, "view", path="other")["text"], "independent")
        self.end()

    def broker(self):
        if os.getenv("SMAT_TEST_RUNNER") != "1":
            self.skipTest("Set SMAT_TEST_RUNNER=1 with a local smat-runner:1 image")
        addr = str(self.home / "runner.sock")

        class Handler(socketserver.StreamRequestHandler):
            def handle(self):
                self.wfile.write(self.server.image.encode() + b"\n")
                if line := self.rfile.readline(host.MAX + 1):
                    response = host.serve(self.connection, self.server.image, line)
                    try:
                        self.wfile.write(json.dumps(response).encode() + b"\n")
                    except BrokenPipeError:
                        pass

        broker = socketserver.ThreadingUnixStreamServer(addr, Handler)
        self.addCleanup(broker.server_close)
        broker.image = host.docker(
            "image", "inspect", "--format", "{{.Id}}", "smat-runner:1"
        )
        threading.Thread(target=broker.serve_forever, daemon=True).start()
        self.addCleanup(broker.shutdown)
        self.enterContext(patch("smat.jobs.SOCKET", addr))
        return jobs.identify()

    def wait(self, peer, key):
        for _ in range(150):
            info = self.result(peer, "job", job=key)
            if info["state"] not in ("queued", "running"):
                return info
            time.sleep(0.1)
        self.fail("Job did not finish")

    def test_real_build_repair_integration(self):
        image = self.broker()
        self.init()
        (self.work / "src").mkdir()
        (self.work / "src/check.c").write_text("int main(void) {return 1;}\n")
        git(self.work, "add", "src")
        git(self.work, "commit", "-m", "test: failing exit", "--", "src")
        a, b = self.start(Task.new(self.work, self.home, runner=image), 2)
        cmd = "git status --short && cc check.c -o /tmp/check && /tmp/check"
        args = {"command": cmd, "cwd": "src"}
        key = uuid4().hex
        first = self.call(b, "execute", args, key)
        self.assertEqual(first, self.call(b, "execute", args, key))
        failed = self.wait(b, first["result"]["job"])
        self.assertEqual(failed.get("exit_code"), 1, failed)
        initial = self.result(a, "view")
        draft = self.result(
            a,
            "amend",
            version=initial["version"],
            edits=[{"path": "src/check.c", "replace": "return 1", "text": "return 0"}],
        )
        passed = self.wait(b, self.result(b, "execute", **args)["job"])
        self.assertEqual(passed.get("exit_code"), 0, passed)
        self.assertIn("M check.c", passed["output"])
        self.assertEqual(passed["tree_id"], draft["tree_id"])
        saved = self.result(
            a, "save", version=draft["version"], message="fix: return success"
        )
        self.result(a, "integrate", commit=saved["head"])
        final = self.wait(
            b, self.result(b, "execute", space="integration", **args)["job"]
        )
        self.assertEqual(final["output"], "")
        evidence = self.c.export(self.run)["task"]["workbench"]["jobs"]
        self.assertEqual(
            [j["matches_integration"] for j in evidence], [True, True, False]
        )
        self.assertEqual(final["exit_code"], 0)
        captured = self.result(
            b,
            "execute",
            command='git switch -c scratch && echo hello > out && git add out && git commit -m "test: generated file"',
            capture=True,
        )["job"]
        info = self.wait(b, captured)
        self.assertEqual(info.get("exit_code"), 0, info)
        self.assertIn("+hello", self.result(a, "view", job=captured, diff=True)["text"])
        v = self.result(a, "view")["version"]
        self.result(a, "amend", version=v, job=captured)
        self.assertEqual(self.result(b, "view", path="out")["text"], "hello\n")
        self.assertFalse((self.work / "out").exists())
        self.assertEqual((self.work / "a").read_text(), "dirty")
        self.assertEqual(git(self.work, "show", ":a"), "staged")
        report = publication.review(self.task, self.end())
        self.assertEqual(report["checks"]["tested_tree"], passed["tree_id"])
        self.assertIn("return 0;", report["diff"])
        self.assertTrue(report["proposed_pr"]["title"].startswith("fix:"))
        self.assertIn(passed["tree_id"], report["proposed_pr"]["body"])
        self.assertFalse(report["proposals"])

    def test_review_boundary_and_lifecycle(self):
        image = self.broker()
        self.init()
        a, b = self.start(
            Task.new(self.work, self.home, runner=image, access="review"), 2
        )
        self.assertEqual(
            self.call(a, "execute", {"command": "true", "capture": True})["error"][
                "code"
            ],
            "DENIED",
        )
        command = """set -e
printf changed >a
python - <<'PYTHON'
import os, subprocess
assert os.getuid()==10001
assert not any(v for k,v in os.environ.items() if k.upper().endswith('_PROXY'))
assert os.listdir('/sys/class/net')==['lo']
assert not any(k.startswith(('SMAT_', 'GH_', 'GITHUB_', 'COPILOT_')) for k in os.environ)
for path in ['/work','/smat-home','/var/run/docker.sock','/tmp/smat-runner.sock','/opt/smat','untracked']:
    assert not os.path.exists(path), path
subprocess.run(['sh','-c','test ! -e /smat-home && test ! -w /usr && ! command -v copilot'],check=True)
print('x'*50000)
PYTHON"""
        row = self.wait(a, self.result(a, "execute", command=command)["job"])
        self.assertEqual(row.get("exit_code"), 0, row)
        self.assertTrue(row["truncated"])
        self.assertEqual(len(row["output"]), 16384)
        self.assertEqual(self.result(b, "view", path="a")["text"], "base\n")
        self.assertEqual(
            self.wait(
                a, self.result(a, "execute", command="sleep 20", seconds=1)["job"]
            )["state"],
            "timeout",
        )
        key = self.result(a, "execute", command="sleep 20")["job"]
        self.assertEqual(
            self.call(b, "job", {"job": key, "cancel": True})["error"]["code"], "DENIED"
        )
        self.assertEqual(
            self.result(a, "job", job=key, cancel=True)["state"], "cancelled"
        )
        key = self.result(b, "execute", command="sleep 20")["job"]
        time.sleep(0.4)
        self.c.pause(self.run)
        self.assertEqual(
            self.c.export(self.run)["task"]["workbench"]["jobs"][0]["state"],
            "interrupted",
        )
        self.end()
