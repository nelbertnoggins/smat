"""Direct mode: transport, process ownership, privacy and fencing."""

import asyncio
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx

from smat import guardian
from smat.api import member_api
from smat.controller import Controller, Fenced, Launch
from smat.db import migrate
from smat.direct import LOGIN, Profile
from smat.gateway import Scripted
from smat.process_runtime import ProcessRuntime, Turn, arguments, boundary, ownership
from smat.waits import Checkpoint

IMAGE = "sha256:" + "a" * 64
PROFILE = Profile(IMAGE, "scripted")


class ProcessTests(unittest.IsolatedAsyncioTestCase):
    def test_no_implicit_paid_route(self):
        for model in ("auto", "gpt-4.1", "", "--access=edit", "not a model", "a" * 65):
            with self.assertRaises(ValueError):
                Profile(IMAGE, LOGIN, model)
        for model in (
            "gpt-6-luna",
            "mai-code-2-flash",
            "gpt-6.1-sol",
            "claude-sonnet-5.6",
        ):
            live = Profile(IMAGE, LOGIN, model)
            self.assertEqual(live.environment()["COPILOT_MODEL"], model)
            self.assertNotIn("COPILOT_PROVIDER_BASE_URL", live.environment())
            with self.assertRaises(ValueError):
                live.environment(12345)
        self.assertEqual(PROFILE.environment(8888)["COPILOT_OFFLINE"], "true")
        for provider in ("openai", "unknown"):
            with self.assertRaises(ValueError):
                Profile(IMAGE, provider)
        with self.assertRaises(ValueError):
            Profile("mutable-tag", "scripted")
        with patch.dict(os.environ, HOME="/work"), self.assertRaises(ValueError):
            boundary()
        args = arguments("/tmp/channel")
        self.assertIn("--disable-builtin-mcps", args)
        self.assertNotIn("shell", args)
        self.assertNotIn("task", args)

    def test_live_model_and_reasoning_effort(self):
        default = Profile(IMAGE, LOGIN, "gpt-6.2-sol")
        high = Profile(IMAGE, LOGIN, default.model, "high")
        self.assertEqual(default.model_args(), ["--model", default.model])
        self.assertEqual(
            high.model_args(), [*default.model_args(), "--reasoning-effort", "high"]
        )
        self.assertEqual(high.environment()["SMAT_EXPECTED_EFFORT"], "high")
        self.assertNotEqual(high.name, default.name)
        self.assertLessEqual(
            len(Profile(IMAGE, LOGIN, default.model, "minimal").name), 128
        )
        self.assertEqual(PROFILE.model_args(), [])
        with self.assertRaises(ValueError):
            Profile(IMAGE, LOGIN, default.model, "bad")
        with self.assertRaises(ValueError):
            Profile(IMAGE, "scripted", effort="high")

    def test_hard_limits_rejected_before_storage(self):
        for name in ("max_calls", "max_tokens", "max_microusd"):
            with self.assertRaisesRegex(ValueError, "hard inference"):
                Controller().create(
                    "goal", "rev", PROFILE.name, PROFILE.provider, **{name: 1}
                )

    def test_batch_bound_retry_identity(self):
        t = Turn("a")
        first = t.request("post", {"type": "FACT", "text": "A"})
        repeat = t.request("post", {"type": "FACT", "text": "A"})
        self.assertNotEqual(first, repeat)
        retry = Turn("a")
        self.assertEqual(first, retry.request("post", {"text": "A", "type": "FACT"}))
        self.assertNotEqual(
            first, Turn("b").request("post", {"text": "A", "type": "FACT"})
        )
        with self.assertRaises(ValueError):
            t.request("stop", {})

    @unittest.skipUnless(sys.platform == "linux", "Linux subreaper")
    async def test_lost_lifeline_reaps_detached_term_ignoring_descendant(self):
        r, w = os.pipe()
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("smat.process_runtime.ROOT", Path(tmp)),
        ):
            lease = Launch("run", "member", 1, "")
            async with ownership(lease) as lock:
                proc = await asyncio.create_subprocess_exec(
                    sys.executable,
                    "-I",
                    guardian.__file__,
                    str(r),
                    sys.executable,
                    "-c",
                    "import os, signal, time\nif not os.fork():\n os.setsid()\n signal.signal(signal.SIGTERM,signal.SIG_IGN)\n print(os.getpid(),flush=True)\ntime.sleep(15)",
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    start_new_session=True,
                    pass_fds=(r, lock),
                )
            os.close(r)
            try:
                pid = int(await asyncio.wait_for(proc.stdout.readline(), 3))
                with self.assertRaises(TimeoutError):
                    async with asyncio.timeout(0.05), ownership(lease):
                        self.fail("second owner")
            finally:
                os.close(w)
            self.assertEqual(await asyncio.wait_for(proc.wait(), 7), 0)
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)
            async with ownership(lease):
                pass

    async def test_interrupted_wait_cannot_succeed(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("smat.process_runtime.ROOT", Path(tmp)),
            patch("smat.process_runtime.HOME", Path(tmp)),
            patch("smat.process_runtime.boundary"),
        ):
            lease = Launch("run", "member", 1, "")
            worker = ProcessRuntime(Path("/work"), "rev", PROFILE, Scripted())
            saved = Checkpoint(uuid4().hex, str(uuid4()))
            (Path(tmp) / "run/member/.git").mkdir(parents=True)
            path = (
                Path(tmp) / ".copilot/session-state" / saved.session_id / "events.jsonl"
            )
            path.parent.mkdir(parents=True)
            path.write_text(
                json.dumps({"type": "tool.execution_start", "data": {}}) + "\n"
            )
            with self.assertRaises(RuntimeError):
                await worker.save(lease, saved, recover=True)
            path.write_text(
                json.dumps(
                    {
                        "type": "tool.execution_complete",
                        "data": {
                            "success": True,
                            "result": {
                                "content": json.dumps(
                                    {
                                        "result": {
                                            "wait_id": saved.wait_id,
                                            "due_at": 123,
                                        }
                                    }
                                )
                            },
                        },
                    }
                )
                + "\n"
            )
            with self.assertRaisesRegex(RuntimeError, "Unconfirmed"):
                await worker.save(lease, saved, recover=True)
            worker.boundary = saved.wait_id
            await worker.save(lease, saved)
            await worker.save(lease, saved, recover=True)


@unittest.skipUnless(os.getenv("SMAT_TEST_MYSQL") == "1", "Requires disposable MySQL")
class ProcessController(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        migrate()

    def setUp(self):
        self.c = Controller()
        self.run = self.c.create(
            "GOAL", "rev", PROFILE.name, PROFILE.provider, concurrent=3, cumulative=3
        )
        self.a = self.activate()
        self.delivery = self.c.claim(self.a)

    def activate(self):
        lease = self.c.launch(self.run)
        self.c.ready(
            lease,
            "process-" + uuid4().hex,
            lease.checkpoint.session_id if lease.checkpoint else str(uuid4()),
        )
        return lease

    def call(self, lease, name, **args):
        return self.c.tool(self.run, lease.token, name, uuid4().hex, args)

    async def test_bound_channel_rejects_identity_overrides_and_revocation(self):
        transport = httpx.ASGITransport(app=member_api(self.c, Scripted()))
        with patch("smat.process_runtime.boundary"):
            worker = ProcessRuntime(Path("/work"), "rev", PROFILE, Scripted())
        worker.turn = Turn(self.delivery.batch_id)
        worker.session_id = str(uuid4())
        worker.lease = self.a
        async with httpx.AsyncClient(
            transport=transport, base_url="http://smat"
        ) as client:
            worker.client = client

            async def members():
                reader = asyncio.StreamReader()
                reader.feed_data(b'{"name":"members","token":"wrong","arguments":{}}\n')
                writer = unittest.mock.Mock()
                writer.drain = unittest.mock.AsyncMock()
                await worker.tool(reader, writer)
                return json.loads(writer.write.call_args.args[0])

            self.assertEqual((await members())["result"]["self"], self.a.member)
            self.c.pause(self.run)
            self.assertEqual((await members())["error"], "FENCED")
            self.c.interrupt(self.run)
            self.c.quiesced(self.run)
            self.c.resume(self.run)
            new = self.activate()
            self.assertEqual((await members())["error"], "FENCED")
            worker.lease = new
            self.assertEqual((await members())["result"]["self"], new.member)
            self.call(new, "retire")
            self.assertEqual((await members())["error"], "FENCED")
        self.assertIsNone(self.c.export(self.run)["model_calls"])
        with self.assertRaises(Fenced):
            self.c.admit_model(self.run, self.a.token, "scripted")

    def test_direct_notices_drain_in_order_and_require_exact_turn_receipts(self):
        self.call(self.a, "recruit", context="fresh", handoff="B")
        b = self.activate()
        for i in range(3):
            self.call(b, "send", member_id=self.a.member, text=f"PRIVATE{i}")
        key = uuid4().hex

        def post():
            return self.c.tool(
                self.run, self.a.token, "post", key, {"type": "FACT", "text": "public"}
            )

        one = post()
        self.assertEqual(one, post())
        two = self.call(self.a, "members")
        three = self.call(self.a, "members")
        self.assertEqual(
            [n["private_notice"]["text"] for n in (one, two, three)],
            ["PRIVATE0", "PRIVATE1", "PRIVATE2"],
        )
        self.assertNotIn("private_notice", self.call(self.a, "members"))
        bad = three | {"private_notice": three["private_notice"] | {"text": "changed"}}
        self.c.acknowledge(
            self.a,
            self.delivery,
            visible="PRIVATE ECHO",
            confirmed=[one, one, two, bad, three | {"request_id": key}],
        )
        # Only the unconfirmed DM needs an ordinary turn.
        self.c.acknowledge(self.a, self.c.claim(self.a))
        fallback = self.c.claim(self.a)
        self.assertIn("PRIVATE2", fallback.text)
        self.c.acknowledge(self.a, fallback)
        self.assertIsNone(self.c.claim(self.a))
        self.call(self.a, "recruit", context="copy", handoff="C")
        self.assertNotIn("PRIVATE", self.c.claim(self.activate()).text)
        record = self.c.export(self.run)
        self.assertEqual(
            sum(
                e["action"] == "delivered" and e["outcome"] == "dm"
                for e in record["events"]
            ),
            3,
        )
        self.assertNotIn("PRIVATE", json.dumps(record))

    def test_old_lease_notice_cannot_consume_a_dm_after_restart(self):
        self.call(self.a, "recruit", context="fresh", handoff="B")
        b = self.activate()
        self.call(b, "send", member_id=self.a.member, text="PRIVATE")
        offer = self.call(self.a, "members")
        self.c.pause(self.run)
        self.c.interrupt(self.run)
        self.c.quiesced(self.run)
        self.c.resume(self.run)
        leases = [self.activate(), self.activate()]
        new = next(lease for lease in leases if lease.member == self.a.member)
        retry = self.c.claim(new, recover=True)
        with self.assertRaises(Fenced):
            self.c.acknowledge(self.a, self.delivery, confirmed=[offer])
        self.c.acknowledge(new, retry, confirmed=[offer])
        self.c.acknowledge(new, self.c.claim(new))
        self.assertIn("PRIVATE", self.c.claim(new).text)

    def test_visible_only_copy_with_unconfirmed_urgent_delivery(self):
        self.c.acknowledge(self.a, self.delivery, visible="VISIBLE")
        self.call(self.a, "recruit", context="copy", handoff="B")
        b = self.activate()
        kickoff = self.c.claim(b)
        self.assertIn("VISIBLE", kickoff.text)
        self.c.acknowledge(b, kickoff)
        self.call(b, "send", member_id=self.a.member, text="PRIVATE", urgent=True)
        notice = self.c.claim(self.a)
        self.assertEqual(notice.kind, "recruitment")
        self.assertEqual(
            self.call(self.a, "members")["private_notice"]["text"], "PRIVATE"
        )
        self.c.acknowledge(self.a, notice)
        dm = self.c.claim(self.a)
        self.assertEqual(dm.kind, "dm")
        self.c.acknowledge(self.a, dm, visible="TAINTED")
        self.call(self.a, "recruit", context="copy", handoff="C")
        text = self.c.claim(self.activate()).text
        self.assertIn("VISIBLE", text)
        self.assertNotIn("PRIVATE", text)
        self.assertNotIn("TAINTED", text)

    def test_unsafe_copy_refused_before_admission(self):
        self.c.acknowledge(self.a, self.delivery, visible="界" * 8192)
        reply = self.call(self.a, "recruit", context="copy", handoff="B")
        self.assertEqual(reply["error"]["code"], "CONTEXT_UNAVAILABLE")
        self.assertEqual(self.c.export(self.run)["counts"]["admitted"], 1)
