"""Stage 2 exit checks against InnoDB, including competing clients and real ACP."""

import asyncio
import json
import os
import subprocess
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from threading import Barrier
from uuid import uuid4

from smat.controller import Controller, Fenced
from smat.db import migrate
from smat.gateway import Scripted, ScriptedTeam, chunks, visible_text
from smat.peers import COPY_BYTES
from smat.supervisor import DockerRuntime, FakeRuntime, supervise


class ContextPolicy(unittest.TestCase):
    def test_provider_export_is_visible_text_only(self):
        stream = chunks(
            {
                "role": "assistant",
                "content": "shown",
                "reasoning": "private",
                "tool_calls": [{"id": "private"}],
            },
            "stop",
        )
        self.assertEqual(visible_text(stream), "shown")

    def test_invalid_team_limits(self):
        for initial, concurrent, cumulative in [
            (0, 1, 1),
            (2, 1, 2),
            (1, 3, 2),
            (1, 1, 101),
        ]:
            with self.assertRaises(ValueError):
                Controller().create(
                    "goal",
                    "rev",
                    "fake",
                    "scripted",
                    initial=initial,
                    concurrent=concurrent,
                    cumulative=cumulative,
                )


def call(lease, name, key=None, **args):
    return Controller().tool(lease.run, lease.token, name, key or uuid4().hex, args)


def recruit(lease, key=None, context="fresh", handoff="review"):
    return call(lease, "recruit", key, context=context, handoff=handoff)


@unittest.skipUnless(os.getenv("SMAT_TEST_MYSQL") == "1", "Requires disposable MySQL")
class Peers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        migrate()

    def setUp(self):
        self.c = Controller()

    def team(self, initial=1, concurrent=3, cumulative=3):
        run = self.c.create(
            "shared goal",
            "rev",
            "fake",
            "scripted",
            initial=initial,
            concurrent=concurrent,
            cumulative=cumulative,
        )
        self.addCleanup(self.c.stopped, run)
        self.addCleanup(self.c.stop, run)
        return self.activate(run)

    def activate(self, run):
        lease = self.c.launch(run)
        self.c.ready(lease, uuid4().hex, uuid4().hex)
        return lease

    def test_concurrent_duplicate_admission_and_lost_response(self):
        a = self.team()
        key = uuid4().hex
        barrier = Barrier(4)

        def attempt(_):
            barrier.wait()
            return recruit(a, key)

        with ThreadPoolExecutor(max_workers=4) as pool:
            replies = list(pool.map(attempt, range(4)))
        receipt = recruit(a, key)
        self.assertEqual(replies, [receipt] * 4)
        self.assertEqual(
            recruit(a, key, handoff="changed")["error"]["code"], "REQUEST_CONFLICT"
        )
        self.assertEqual(call(a, "members", key)["error"]["code"], "REQUEST_CONFLICT")
        self.assertEqual(len(call(a, "members")["result"]["members"]), 2)
        result = receipt["result"]
        op = result["operation_id"]

        def operation(lease):
            return call(lease, "operation", operation_id=op)

        self.assertEqual(operation(a)["result"], result)
        b = self.activate(a.run)
        self.assertEqual(result["member_id"], b.member)
        self.assertEqual(operation(a)["result"]["state"], "active")
        self.assertEqual(recruit(a, key), receipt)
        self.assertEqual(operation(b)["error"]["code"], "NOT_FOUND")
        with self.assertRaises(Fenced):
            self.c.launch(a.run)
        self.assertEqual(call(b, "members")["result"]["self"], b.member)
        self.assertEqual(recruit(b, key)["result"]["state"], "provisioning")

    def test_last_permit_race_and_failed_launch_accounting(self):
        a = self.team(initial=2, cumulative=4)
        b = self.activate(a.run)
        barrier = Barrier(2)

        def attempt(lease):
            key = uuid4().hex
            barrier.wait()
            return lease, key, recruit(lease, key)

        with ThreadPoolExecutor(max_workers=2) as pool:
            trials = list(pool.map(attempt, (a, b)))
        ((winner, _, accepted),) = [x for x in trials if "result" in x[2]]
        ((loser, key, rejected),) = [x for x in trials if "error" in x[2]]
        self.assertEqual(rejected["error"]["code"], "LIMIT")
        child = self.c.launch(a.run)
        self.assertEqual(child.member, accepted["result"]["member_id"])
        self.c.launch_failed(child)
        with self.assertRaises(Fenced):
            self.c.ready(child, "c", "s")
        status = call(
            winner, "operation", operation_id=accepted["result"]["operation_id"]
        )
        self.assertEqual(status["result"]["state"], "failed")
        self.assertEqual(recruit(loser, key), rejected)
        self.assertIn("result", recruit(loser))
        self.c.launch_failed(self.c.launch(a.run))
        self.assertEqual(recruit(winner)["error"]["code"], "LIMIT")
        self.assertEqual(len(self.c.export(a.run)["members"]), 4)

    def test_immutable_copy_excludes_future_data_and_private_context(self):
        a = self.team(concurrent=4, cumulative=4)
        self.c.assistant(a.run, a.token, "public observation")
        call(a, "post", type="FACT", text="shared tool result")
        call(a, "search", types=["FACT"])
        recruit(a, context="copy", handoff="copied handoff")
        self.c.assistant(a.run, a.token, "future data")
        b = self.activate(a.run)
        kickoff = self.c.claim(b)
        self.assertIn("copied handoff", kickoff.text)
        self.assertLess(
            kickoff.text.index("public observation"),
            kickoff.text.index("shared tool result"),
        )
        self.assertNotIn("future data", kickoff.text)
        self.assertNotIn(a.token, kickoff.text)
        self.c.acknowledge(b, kickoff)
        call(a, "send", member_id=b.member, text="private DM")
        dm = self.c.claim(b)
        self.assertIn("private DM", dm.text)
        self.c.assistant(b.run, b.token, "private echo")
        recruit(b, context="copy", handoff="third")
        c = self.activate(a.run)
        copy = self.c.claim(c).text
        self.assertIn("public observation", copy)
        self.assertNotIn("private", copy)
        recruit(b, context="fresh", handoff="fourth")
        d = self.activate(a.run)
        fresh = self.c.claim(d).text
        self.assertIn("fourth", fresh)
        self.assertIn("shared goal", fresh)
        for text in ("private", "public observation", "copied handoff", "history"):
            self.assertNotIn(text, fresh)
        exported = json.dumps(self.c.export(a.run))
        for text in ("copied handoff", "private", "future data", a.token, b.token):
            self.assertNotIn(text, exported)

    def test_bad_handoff_or_oversized_context_costs_no_identity(self):
        a = self.team()
        for handoff in ("", "   "):
            self.assertEqual(
                recruit(a, handoff=handoff)["error"]["code"], "HANDOFF_REQUIRED"
            )
        self.assertEqual(recruit(a, context="fork")["error"]["code"], "INVALID_REQUEST")
        self.assertEqual(
            call(a, "recruit", handoff="test", context="copy", history=[])["error"][
                "code"
            ],
            "INVALID_REQUEST",
        )
        self.c.assistant(a.run, a.token, "x" * COPY_BYTES)
        self.assertEqual(
            recruit(a, context="copy")["error"]["code"], "CONTEXT_UNAVAILABLE"
        )
        self.assertEqual(len(self.c.export(a.run)["members"]), 1)
        self.assertIn("result", recruit(a))

    def test_ordered_dm_replays_and_lease_scoped_receipts(self):
        a = self.team()
        other = self.team()
        member = recruit(a)["result"]["member_id"]
        self.assertEqual(
            call(other, "send", member_id=member, text="x")["error"]["code"],
            "NOT_FOUND",
        )
        key = uuid4().hex

        def send(text):
            return call(a, "send", key, member_id=member, text=text)

        receipt = send("private one")
        self.assertEqual(send("private one"), receipt)
        self.assertEqual(send("changed")["error"]["code"], "REQUEST_CONFLICT")
        call(a, "send", member_id=member, text="private two")
        b = self.activate(a.run)
        kickoff = self.c.claim(b)
        self.assertNotIn("private one", kickoff.text)
        self.assertIsNone(self.c.claim(b))
        self.c.acknowledge(b, kickoff)
        first = self.c.claim(b)
        self.assertIn(receipt["result"]["event_id"], first.text)
        self.assertIn("private one", first.text)
        self.assertFalse(self.c.finish_if_idle(a.run, None))
        for wrong in (other, a, replace(b, epoch=b.epoch + 1)):
            with self.assertRaises(Fenced):
                self.c.acknowledge(wrong, first)
        with self.assertRaises(Fenced):
            self.c.acknowledge(b, replace(first, batch_id=str(uuid4())))
        retry = Controller().claim(b, recover=True)
        self.assertEqual(retry.batch_id, first.batch_id)
        self.assertEqual(retry.seq, first.seq)
        self.assertIn("Uncertain delivery", retry.text)
        self.c.acknowledge(b, retry)
        Controller().acknowledge(b, first)
        second = self.c.claim(b)
        self.assertIn("private two", second.text)
        self.c.acknowledge(b, second)
        self.assertIsNone(self.c.claim(b))
        events = self.c.export(a.run)["events"]
        self.assertEqual(
            sum(e["action"] == "delivered" and e["outcome"] == "dm" for e in events), 2
        )
        self.c.stop(a.run)
        with self.assertRaises(Fenced):
            self.c.claim(b)
        with self.assertRaises(Fenced):
            self.c.acknowledge(b, second)

    def test_failed_recruit_notifies_parent_without_ending_its_turn(self):
        c = self.c
        run = c.create(
            "goal", "rev", "fake", "scripted-team", concurrent=2, cumulative=2
        )
        seen = []
        continued = asyncio.Event()
        started = asyncio.Event()

        class Broken(FakeRuntime):
            async def start(self, lease, client):
                started.set()
                await continued.wait()
                raise RuntimeError("launch failed")

            async def remove(self):
                seen.append(c.export(run)["members"][1]["state"])

        class Parent(FakeRuntime):
            def peer(self):
                return Broken()

            async def prompt(self, text):
                if "Shared goal:" in text:
                    args = {"handoff": "inspect", "context": "fresh"}
                    await self.call(
                        "/tools/recruit", {"request_id": uuid4().hex, "arguments": args}
                    )
                    await started.wait()
                    seen.append("continued")
                    continued.set()
                    return "parent result"
                seen.append("failed" if "failed" in text else "unexpected")
                return "private answer"

        result = asyncio.run(
            asyncio.wait_for(supervise(c, run, Parent(), ScriptedTeam()), 5)
        )
        self.assertEqual(seen, ["continued", "provisioning", "failed"])
        self.assertEqual(result["answer"], "parent result")
        self.assertEqual(result["members"][1]["state"], "failed")
        self.assertEqual(result["stop_reason"], "turn_complete")

    def test_multiple_initial_peers_and_single_supervisor(self):
        run = self.c.create(
            "goal", "rev", "fake", "scripted", initial=2, concurrent=2, cumulative=2
        )
        result = asyncio.run(supervise(self.c, run, FakeRuntime(), Scripted()))
        self.assertEqual(len(result["members"]), 2)
        self.assertEqual(len(result["notes"]), 2)
        self.assertEqual(result["model_calls"], 6)
        self.assertTrue(all(m["recruiter"] is None for m in result["members"]))
        a = self.team(initial=2)
        with self.assertRaises(Fenced):
            asyncio.run(supervise(self.c, a.run, FakeRuntime(), Scripted()))
        self.assertTrue(self.c.running(a.run))

    def demo(self, runtime, rev):
        provider = ScriptedTeam()
        run = self.c.create(
            "Test peer messaging",
            rev,
            runtime.name,
            provider.mode,
            concurrent=3,
            cumulative=3,
            max_calls=13,
            seconds=60,
        )
        result = asyncio.run(supervise(self.c, run, runtime, provider))
        self.assertEqual(result["stop_reason"], "turn_complete")
        self.assertEqual(result["model_calls"], 13)
        a, b, c = result["members"]
        self.assertEqual(
            [a["recruiter"], b["recruiter"], c["recruiter"]],
            [None, a["member_id"], b["member_id"]],
        )
        self.assertEqual([b["context_mode"], c["context_mode"]], ["copy", "fresh"])
        self.assertEqual(
            {n["text"]: n["author"] for n in result["notes"]},
            {
                "SMAT_COPY_CHECK": a["member_id"],
                "SMAT_DM_OK": b["member_id"],
                "SMAT_FRESH_OK": c["member_id"],
            },
        )
        for key in ("container_id", "session_id"):
            self.assertEqual(len({m[key] for m in result["members"]}), 3)
        self.assertFalse(any(m["pending"] for m in result["members"]))
        delivered = [
            e["outcome"] for e in result["events"] if e["action"] == "delivered"
        ]
        self.assertCountEqual(delivered, ["kickoff"] * 3 + ["recruitment"] * 2 + ["dm"])
        self.assertNotIn("SMAT_PRIVATE_CHECK", json.dumps(result))
        return run

    def test_fake_peer_delivery(self):
        self.demo(FakeRuntime(), "rev")

    @unittest.skipUnless(
        os.getenv("SMAT_TEST_COPILOT") == "1", "Requires Docker worker and Node 24"
    )
    def test_three_real_copilot_sessions(self):
        repo = Path(__file__).resolve().parents[1]
        rev = subprocess.check_output(
            ["git", "-C", repo, "rev-parse", "HEAD"], text=True
        ).strip()
        recovered = []
        controller = self.c

        class ReplayOnce(DockerRuntime):
            def peer(self):
                return ReplayOnce(self.repo, self.revision, image=self.image)

            async def start(self, lease, client):
                self.lease = lease
                return await super().start(lease, client)

            async def deliver(self, delivery):
                result = await super().deliver(delivery)
                if delivery.kind == "dm":
                    # Lose the host reply after fsync but before MySQL acknowledgement.
                    retry = controller.claim(self.lease, recover=True)
                    recovered.append(await super().deliver(retry))
                return result

        run = self.demo(ReplayOnce(repo, rev), rev)
        self.assertEqual(recovered, [None])
        for args in [("ps", "-aq"), ("volume", "ls", "-q")]:
            self.assertFalse(
                subprocess.check_output(
                    ["docker", *args, "--filter", "label=smat.run=" + run]
                )
            )
