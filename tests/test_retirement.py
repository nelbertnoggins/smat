"""Stage 3: race real InnoDB clients, then exercise the worker boundary."""

import asyncio
import json
import os
import subprocess
import tarfile
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from smat.controller import Controller, Fenced
from smat.db import migrate, transaction
from smat.gateway import ScriptedRetirement
from smat.supervisor import DockerRuntime, FakeRuntime, supervise


def call(lease, name, key=None, **args):
    return Controller().tool(lease.run, lease.token, name, key or uuid4().hex, args)


def recruit(lease, context="fresh"):
    return call(lease, "recruit", context=context, handoff="review")


def post(lease, text, kind="FACT", **kwargs):
    return call(lease, "post", text=text, type=kind, **kwargs)["result"]["note_id"]


def search(lease, **kwargs):
    return call(lease, "search", **kwargs)["result"]["notes"]


def edit(lease, note, text, version=1, **kwargs):
    return call(
        lease, "edit", note_id=note, expected_version=version, text=text, **kwargs
    )


def race(*actions):
    barrier = Barrier(len(actions))

    def attempt(action):
        barrier.wait()
        return action()

    with ThreadPoolExecutor(max_workers=len(actions)) as pool:
        return list(pool.map(attempt, actions))


@unittest.skipUnless(os.getenv("SMAT_TEST_MYSQL") == "1", "Requires disposable MySQL")
class Retirement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        migrate()

    def setUp(self):
        self.c = Controller()

    def team(self, *, initial=2, concurrent=2, cumulative=3):
        run = self.c.create(
            "goal",
            "rev",
            "fake",
            "scripted",
            initial=initial,
            concurrent=concurrent,
            cumulative=cumulative,
        )
        self.addCleanup(self.c.stopped, run)
        self.addCleanup(self.c.stop, run)
        return [self.activate(run) for _ in range(initial)]

    def activate(self, run):
        lease = self.c.launch(run)
        self.c.ready(lease, uuid4().hex, uuid4().hex)
        return lease

    def revisions(self, run, note):
        with transaction() as cur:
            cur.execute(
                """SELECT version,editor,cause,content,detail FROM revisions
                           WHERE run_id=%s AND note_id=%s ORDER BY version""",
                (run, note),
            )
            return list(cur.fetchall())

    def test_peer_revision_and_tombstone_are_versioned_and_replayable(self):
        a, b = self.team()
        (other,) = self.team(initial=1)
        note = post(a, "stale", "CLAIM", detail="keep")
        successor = post(b, "second", "CLAIM")
        self.assertEqual(edit(other, note, "bad")["error"]["code"], "NOT_FOUND")
        for bad in (
            {"text": " "},
            {"expected_version": True},
            {"expected_version": 0},
            {"owner": b.member},
            {"type": "FACT"},
            {"detail": "x" * 8193},
        ):
            args = {"text": "updated", "expected_version": 1, "note_id": note} | bad
            self.assertEqual(call(b, "edit", **args)["error"]["code"], "INVALID_NOTE")
        key = uuid4().hex
        receipt = edit(b, note, "updated", key=key)
        self.assertEqual(receipt["result"], {"note_id": note, "version": 2})
        self.assertEqual(edit(b, note, "updated", key=key), receipt)
        self.assertEqual(
            edit(b, note, "different", key=key)["error"]["code"], "REQUEST_CONFLICT"
        )
        self.assertFalse(search(a, query="stale"))
        self.assertEqual(
            search(a, note_id=note),
            [
                {
                    "note_id": note,
                    "type": "CLAIM",
                    "owner": a.member,
                    "author": a.member,
                    "text": "updated",
                    "detail": "keep",
                    "version": 2,
                }
            ],
        )
        edit(a, note, "updated", 2, detail=None)
        self.assertIsNone(search(b, note_id=note)[0]["detail"])
        reject = uuid4().hex
        stale = call(a, "delete", reject, note_id=note, expected_version=2)
        self.assertEqual(stale["error"]["code"], "VERSION_CONFLICT")
        key = uuid4().hex
        deleted = call(b, "delete", key, note_id=note, expected_version=3)
        self.assertEqual(deleted["result"]["version"], 4)
        self.assertEqual(
            call(b, "delete", key, note_id=note, expected_version=3), deleted
        )
        self.assertEqual(
            call(a, "delete", reject, note_id=note, expected_version=2), stale
        )
        self.assertEqual(edit(b, note, "resurrect", 4)["error"]["code"], "NOT_FOUND")
        self.assertFalse(search(a, note_id=note))
        self.assertEqual(
            search(a, types=["CLAIM"], cursor=note)[0]["note_id"], successor
        )
        call(a, "retire")
        self.c.retired(a)
        self.c.stop(a.run)
        revisions = self.revisions(a.run, note)
        self.assertEqual(
            [r["cause"] for r in revisions], ["post", "edit", "edit", "delete"]
        )
        self.assertEqual(
            [r["editor"] for r in revisions], [a.member, b.member, a.member, b.member]
        )
        self.assertEqual([r["detail"] for r in revisions], ["keep", "keep", None, None])

    def test_race_editors_then_retire_against_an_edit(self):
        a, b = self.team()
        note = post(a, "draft", "CLAIM")
        writes = race(lambda: edit(a, note, "first"), lambda: edit(b, note, "second"))
        self.assertCountEqual(
            [w.get("error", {}).get("code", "ok") for w in writes],
            ["ok", "VERSION_CONFLICT"],
        )
        update, retirement = race(
            lambda: edit(b, note, "third", 2), lambda: call(a, "retire")
        )
        self.assertEqual(retirement["result"]["state"], "retiring")
        self.c.retired(a)
        versions = self.revisions(a.run, note)
        if "result" in update:
            self.assertEqual(versions[-1]["content"], "third")
            self.assertEqual(len(versions), 4)
        else:
            self.assertEqual(update["error"]["code"], "NOT_FOUND")
            self.assertEqual(len(versions), 3)
        self.assertEqual(versions[-1]["cause"], "retire")
        self.assertEqual(versions[-1]["editor"], a.member)
        self.assertEqual(versions[-1]["content"], versions[-2]["content"])
        self.assertFalse(search(b, types=["CLAIM"]))
        self.assertEqual(
            edit(b, note, "late", len(versions))["error"]["code"], "NOT_FOUND"
        )

    def test_self_only_fence_permit_and_inbox_boundary(self):
        a, b = self.team()
        self.assertEqual(
            call(a, "retire", member_id=b.member)["error"]["code"], "INVALID_REQUEST"
        )
        self.assertEqual(
            call(a, "retire", reason="x" * 2049)["error"]["code"], "INVALID_REQUEST"
        )
        mine = post(a, "mine", "CLAIM")
        other = post(b, "other", "CLAIM")
        finding = post(a, "finding")
        edit(b, mine, "narrowed")
        edit(a, other, "in progress")
        for lease in (a, b):
            self.c.acknowledge(lease, self.c.claim(lease))
        call(b, "send", member_id=a.member, text="dispatched")
        current = self.c.claim(a)
        pending = call(b, "send", member_id=a.member, text="never delivered")["result"]
        key = uuid4().hex
        receipt = call(a, "retire", key, reason="private reason")
        self.assertEqual(
            receipt["result"], {"member_id": a.member, "state": "retiring"}
        )
        for action in (
            lambda: call(a, "retire", key, reason="private reason"),
            lambda: post(a, "late"),
            lambda: search(a, query="late"),
            lambda: recruit(a),
            lambda: self.c.admit_model(a.run, a.token, "scripted"),
            lambda: self.c.claim(a, recover=True),
            lambda: self.c.acknowledge(a, current),
            lambda: self.c.retired(replace(a, epoch=a.epoch + 1)),
        ):
            with self.assertRaises(Fenced):
                action()
        self.assertEqual(
            call(b, "send", member_id=a.member, text="late")["error"]["code"],
            "NOT_FOUND",
        )
        self.assertEqual(recruit(b)["error"]["code"], "LIMIT")
        warning = self.c.claim(b)
        self.assertEqual(warning.kind, "nondelivery")
        self.assertIn(pending["event_id"], warning.text)
        self.assertNotIn("never delivered", warning.text)
        self.c.acknowledge(b, warning)
        self.assertIsNone(self.c.claim(b))
        self.assertFalse(self.c.finish_if_idle(a.run, None))
        self.assertEqual([n["note_id"] for n in search(b, types=["CLAIM"])], [other])
        self.c.retired(a)
        self.c.retired(a)
        self.assertIn("result", edit(b, finding, "verified"))
        self.assertIn("result", recruit(b))
        c = self.activate(a.run)
        call(b, "retire")
        self.c.retired(b)
        self.assertEqual(recruit(c)["error"]["code"], "LIMIT")
        self.assertEqual(search(c, query="verified")[0]["author"], a.member)
        data = self.c.export(a.run)
        self.assertEqual(data["model_calls"], 0)
        self.assertNotIn("private reason", json.dumps(data))
        self.assertEqual(data["members"][0]["pending"], 0)
        self.assertEqual(
            [e["outcome"] for e in data["events"] if e["action"] == "sealed"],
            ["dm", "recruitment"],
        )

    def test_queued_replayed_and_nested_copies_resolve_only_current_hits(self):
        (a,) = self.team(initial=1, concurrent=3)
        old = post(a, "obsolete", detail="old detail")
        removed = post(a, "tombstone")
        claim = post(a, "release me", "CLAIM")
        other = post(a, "obsolete keyword")
        search(a, query="obsolete")
        search(a, note_id=old)
        search(a, types=["CLAIM"])
        search(a, note_id=removed)
        self.assertIn("result", recruit(a, context="copy"))
        b = self.activate(a.run)
        edit(a, old, "latest", detail="latest detail")
        edit(a, other, "no longer matches")
        post(a, "obsolete future hit")
        call(a, "delete", note_id=removed, expected_version=1)
        call(a, "retire")
        self.c.retired(a)
        first = self.c.claim(b)
        for stale in (
            "obsolete",
            "old detail",
            "tombstone",
            removed,
            claim,
            "release me",
            "no longer matches",
        ):
            self.assertNotIn(stale, first.text)
        self.assertIn("latest detail", first.text)
        edit(b, old, "again", 2, detail="second detail")
        retry = self.c.claim(b, recover=True)
        self.assertIn("second detail", retry.text)
        self.assertNotIn("latest", retry.text)
        self.c.acknowledge(b, retry)
        self.assertIn("result", recruit(b, context="copy"))
        c = self.activate(a.run)
        call(b, "delete", note_id=old, expected_version=3)
        nested = self.c.claim(c)
        for stale in (old, "latest", "obsolete", "second detail", "again", removed):
            self.assertNotIn(stale, nested.text)
        self.assertIn("latest detail", first.text)
        self.assertEqual(
            [n["text"] for n in self.c.export(a.run)["notes"]],
            ["no longer matches", "obsolete future hit"],
        )

    def test_operator_stop_does_not_replace_or_finish_retirement(self):
        a, b = self.team()
        mine = post(a, "mine", "CLAIM")
        other = post(b, "theirs", "CLAIM")
        call(a, "retire")
        self.c.stop(a.run)
        with self.assertRaises(Fenced):
            self.c.stopped(a.run)
        self.c.retired(a)
        self.c.stopped(a.run)
        self.assertEqual(
            [m["state"] for m in self.c.export(a.run)["members"]],
            ["retired", "stopped"],
        )
        for note, cause in [(mine, "retire"), (other, "stop")]:
            self.assertEqual(
                [r["cause"] for r in self.revisions(a.run, note)], ["post", cause]
            )

    def test_copy_admitted_before_an_oversized_edit_remains_bounded(self):
        (a,) = self.team(initial=1)
        note = post(a, "short")
        search(a, note_id=note)
        self.assertIn("result", recruit(a, context="copy"))
        edit(a, note, "expanded", detail="🐈" * 8192)
        b = self.activate(a.run)
        text = self.c.claim(b).text
        self.assertIn("refresh_by_id", text)
        self.assertIn(note, text)
        self.assertNotIn("🐈", text)

    def test_cleanup_retries_while_recruit_runs_and_fenced_turn_never_finishes(self):
        c = self.c
        run = c.create(
            "goal", "rev", "fake", "scripted-retirement", concurrent=2, cumulative=2
        )
        release = asyncio.Event()
        events = []

        class Parent(FakeRuntime):
            async def prompt(self, goal):
                recruit(self.lease)
                call(self.lease, "retire")
                try:
                    await asyncio.Future()
                finally:
                    events.append("cancelled")

            async def archive(self, lease):
                await release.wait()
                events.append("archive")
                if events.count("archive") == 1:
                    raise OSError("transient")

            async def remove(self):
                events.append(c.export(run)["members"][0]["state"])

            def peer(self):
                return Child()

        class Child(FakeRuntime):
            async def prompt(self, goal):
                events.append("continued")
                post(self.lease, "independent")
                release.set()
                return "ok"

        result = asyncio.run(
            asyncio.wait_for(supervise(c, run, Parent(), ScriptedRetirement()), 5)
        )
        self.assertCountEqual(
            events, ["cancelled", "continued", "archive", "archive", "retiring"]
        )
        self.assertEqual(result["notes"][0]["text"], "independent")
        self.assertEqual(
            [m["state"] for m in result["members"]], ["retired", "stopped"]
        )

    def test_exhausted_archive_does_not_remove_work_or_confirm_cleanup(self):
        c = self.c
        run = c.create("goal", "rev", "fake", "scripted-retirement")
        attempts = []

        class Broken(FakeRuntime):
            async def prompt(self, goal):
                call(self.lease, "retire")
                return "too late"

            async def archive(self, lease):
                attempts.append(lease)
                raise OSError("archive error")

            async def remove(self):
                raise AssertionError("work must survive")

        with self.assertRaisesRegex(OSError, "archive error"):
            asyncio.run(supervise(c, run, Broken(), ScriptedRetirement()))
        self.assertEqual(len(attempts), 3)
        data = c.export(run)
        self.assertEqual(data["state"], "stopping")
        self.assertEqual(data["members"][0]["state"], "retiring")
        self.assertIsNone(data["answer"])
        c.retired(attempts[0])
        c.stopped(run)

    def demo(self, runtime, revision):
        run = self.c.create(
            "Check retirement",
            revision,
            runtime.name,
            "scripted-retirement",
            concurrent=2,
            cumulative=2,
            max_calls=10,
            seconds=60,
        )
        result = asyncio.run(supervise(self.c, run, runtime, ScriptedRetirement()))
        self.assertEqual(result["stop_reason"], "turn_complete")
        self.assertEqual(result["model_calls"], 10)
        self.assertEqual(result["state"], "stopped")
        self.assertIsNone(result["answer"])
        a, b = result["members"]
        for member in (a, b):
            self.assertEqual(member["state"], "retired")
            self.assertEqual(member["pending"], 0)
            self.assertGreaterEqual(member["retired_ms"], member["retiring_ms"])
        self.assertEqual(b["recruiter"], a["member_id"])
        (note,) = result["notes"]
        self.assertEqual(
            (note["author"], note["text"], note["version"]),
            (a["member_id"], "SMAT_REVIEW_OK", 2),
        )
        self.assertEqual(
            self.revisions(run, note["note_id"])[-1]["editor"], b["member_id"]
        )
        return result

    def test_fake_retirement(self):
        self.demo(FakeRuntime(), "rev")

    @unittest.skipUnless(
        os.getenv("SMAT_TEST_COPILOT") == "1", "Requires Docker worker and Node 24"
    )
    def test_real_retirement_archives_only_the_checkout(self):
        repo = Path(__file__).resolve().parents[1]
        revision = subprocess.check_output(
            ["git", "-C", repo, "rev-parse", "HEAD"], text=True
        ).strip()

        class Dirty(DockerRuntime):
            async def start(self, lease, client):
                cid, sid = await super().start(lease, client)
                await asyncio.to_thread(
                    subprocess.run,
                    ["docker", "exec", cid, "touch", "/member/work/untracked"],
                    check=True,
                )
                return cid, sid

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, SMAT_ARCHIVES_DIR=tmp),
        ):
            result = self.demo(Dirty(repo, revision), revision)
            run = result["run_id"]
            for i, member in enumerate(result["members"]):
                path = Path(tmp) / run / (member["member_id"] + ".tar")
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                with tarfile.open(path) as archive:
                    names = archive.getnames()
                    self.assertIn("work/.git/HEAD", names)
                    self.assertTrue(all(name.split("/")[0] == "work" for name in names))
                    self.assertEqual("work/untracked" in names, i == 0)
            for args in [("ps", "-aq"), ("volume", "ls", "-q")]:
                self.assertFalse(
                    subprocess.check_output(
                        ["docker", *args, "--filter", "label=smat.run=" + run]
                    )
                )
