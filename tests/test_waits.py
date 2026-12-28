"""Stage 4: concurrent InnoDB clients, foreground timers and real ACP recovery."""

import asyncio
import json
import os
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier, Event
from unittest.mock import patch
from uuid import uuid4

import httpx

from smat.api import member_api
from smat.controller import Controller, Fenced
from smat.db import migrate
from smat.gateway import ScriptedWait, chunks, tool_request
from smat.supervisor import DockerRuntime, FakeRuntime, docker, supervise


class Timer:
    mode = "timer"

    async def complete(self, data):
        messages = data["messages"]
        prompt = next(m["content"] for m in reversed(messages) if m["role"] == "user")
        if "Shared goal:" in prompt:
            return tool_request("wait", {"duration_ms": 200, "reason": "BEFORE_TIMER"})
        if "timeout" not in prompt or "BEFORE_TIMER" not in json.dumps(messages):
            raise ValueError("Wrong restored conversation")
        return chunks({"role": "assistant", "content": "AWAKE"}, "stop")


def race(*actions):
    barrier = Barrier(len(actions))

    def attempt(action):
        barrier.wait()
        return action()

    with ThreadPoolExecutor(max_workers=len(actions)) as pool:
        return list(pool.map(attempt, actions))


@unittest.skipUnless(os.getenv("SMAT_TEST_MYSQL") == "1", "Requires disposable MySQL")
class Waits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        migrate()

    def setUp(self):
        self.now = 1000
        self.c = Controller(lambda: self.now)

    def team(self, n=2):
        run = self.c.create(
            "goal", "rev", "fake", "timer", initial=n, concurrent=n, cumulative=n + 3
        )
        self.addCleanup(self.c.stopped, run)
        self.addCleanup(self.c.stop, run)
        return [self.activate(run) for _ in range(n)]

    def activate(self, run):
        lease = self.c.launch(run)
        self.c.ready(lease, uuid4().hex, uuid4().hex)
        kickoff = self.c.claim(lease)
        self.assertEqual(kickoff.kind, "kickoff")
        return lease

    def call(self, lease, tool, key=None, **args):
        return Controller(self.c.clock).tool(
            lease.run, lease.token, tool, key or uuid4().hex, args
        )

    def wait(self, lease, *, save=True, key=None):
        result = self.call(
            lease, "wait", key, duration_ms=500, reason="private reason"
        )["result"]
        self.assertEqual(result["due_at"], self.now + 500)
        if save:
            self.c.suspended(lease, result["wait_id"])
        return result["wait_id"]

    def wake(self, caller, target, wid, **kwargs):
        return self.call(caller, "wake", member_id=target.member, wait_id=wid, **kwargs)

    def recruit(self, lease):
        return self.call(lease, "recruit", context="fresh", handoff="review")

    def test_strict_inputs_members_and_self_only_wait(self):
        a, b = self.team()
        for args in (
            {},
            {"duration_ms": 1, "member_id": b.member},
            {"duration_ms": 1, "reason": "x" * 2049},
            *(
                {"duration_ms": n}
                for n in [None, 0, -1, 1.2, "1", True, 120000, 120001]
            ),
        ):
            self.assertEqual(
                self.call(a, "wait", **args)["error"]["code"], "INVALID_REQUEST"
            )
        self.assertEqual(self.wake(a, b, uuid4().hex)["error"]["code"], "NOT_WAITING")
        self.assertEqual(
            self.call(a, "wake", member_id=b.member)["error"]["code"], "INVALID_REQUEST"
        )
        wid = self.wait(a, save=False)
        team = self.call(b, "members")["result"]["members"]
        self.assertIn(
            {
                "member_id": a.member,
                "state": "suspending",
                "wait_id": wid,
                "due_at": 1500,
            },
            team,
        )
        (other,) = self.team(1)
        self.assertEqual(self.wake(other, a, wid)["error"]["code"], "NOT_WAITING")
        self.assertEqual(self.wake(b, a, uuid4().hex)["error"]["code"], "STALE_WAIT")
        self.assertNotIn("private reason", json.dumps(self.c.export(a.run)))

    def test_wake_latches_before_checkpoint_and_fences_old_and_pre_ready_leases(self):
        a, b = self.team()
        self.call(a, "post", type="CLAIM", text="still mine")
        self.c.admit_model(a.run, a.token, "timer")
        key = uuid4().hex
        wid = self.wait(a, save=False, key=key)
        for action in [
            lambda: self.c.admit_model(a.run, a.token, "timer"),
            lambda: self.call(a, "members"),
            lambda: self.c.claim(a),
        ]:
            with self.assertRaises(Fenced):
                action()
        self.assertEqual(self.recruit(b)["error"]["code"], "LIMIT")
        self.call(b, "send", member_id=a.member, text="first dm")
        request = uuid4().hex
        receipt = self.wake(b, a, wid, key=request, reason="private wake")
        self.assertEqual(
            receipt, self.wake(b, a, wid, key=request, reason="private wake")
        )
        self.assertEqual(
            self.wake(b, a, wid, key=request)["error"]["code"], "REQUEST_CONFLICT"
        )
        self.assertIsNone(self.c.launch(a.run, optional=True))
        restarted = Controller(self.c.clock)
        self.assertEqual(restarted.suspending(a.run)[a.member, a.epoch].wait_id, wid)
        restarted.suspended(a, wid)
        restarted.suspended(a, wid)
        restored = restarted.launch(a.run)
        self.assertEqual((restored.member, restored.epoch), (a.member, 2))
        self.assertEqual(restored.checkpoint.wait_id, wid)
        self.assertNotEqual(a.token, restored.token)
        for token in (a.token, restored.token):
            with self.assertRaises(Fenced):
                restarted.admit_model(a.run, token, "timer")
        with self.assertRaises(Fenced):
            self.c.ready(restored, "other", "fresh")
        self.call(b, "send", member_id=a.member, text="second dm")
        self.c.ready(restored, "other", restored.checkpoint.session_id)
        with self.assertRaises(Fenced):
            self.c.admit_model(a.run, a.token, "timer")
        for kind, text in [
            ("wake", "private wake"),
            ("dm", "first dm"),
            ("dm", "second dm"),
        ]:
            delivery = self.c.claim(restored)
            self.assertEqual(delivery.kind, kind)
            self.assertIn(text, delivery.text)
            self.c.acknowledge(restored, delivery)
        self.assertIsNone(self.c.claim(restored))
        self.assertEqual(self.wake(b, a, wid)["result"], receipt["result"])
        self.assertEqual(self.wait(restored, key=key, save=False), wid)
        second = self.wait(restored)
        self.assertNotEqual(second, wid)
        self.assertEqual(self.wake(b, a, wid)["error"]["code"], "STALE_WAIT")
        record = self.c.export(a.run)
        self.assertEqual(record["notes"][0]["owner"], a.member)
        self.assertNotIn("private wake", json.dumps(record))
        self.assertEqual(record["model_calls"], 1)
        self.assertEqual(record["members"][0]["state"], "waiting")

    def test_race_two_wakes_and_overdue_timer_one_resume_one_cause(self):
        a, b, c = self.team(3)
        wid = self.wait(a)
        self.call(c, "send", member_id=a.member, text="queued")
        self.assertIsNone(self.c.launch(a.run, optional=True))
        self.now += 500

        def launch():
            return Controller(self.c.clock).launch(a.run, optional=True)

        one, two, *launches = race(
            lambda: self.wake(b, a, wid, reason="one"),
            lambda: self.wake(c, a, wid, reason="two"),
            launch,
            launch,
        )
        self.assertEqual(one["result"], two["result"])
        (lease,) = [l for l in launches if l]
        self.c.ready(lease, "cid", lease.checkpoint.session_id)
        delivery = self.c.claim(lease)
        self.assertIn(one["result"]["cause"], delivery.text)
        self.c.acknowledge(lease, delivery)
        self.assertEqual(self.c.claim(lease).kind, "dm")
        self.assertIsNone(launch())
        actions = [e["action"] for e in self.c.export(a.run)["events"]]
        for name in ("resume", "wake_cause", "checkpoint"):
            self.assertEqual(actions.count(name), 1)

    def test_full_cap_fifo_and_priority_over_recruits(self):
        a, b, c = self.team(3)
        wa, wb = self.wait(a), self.wait(b)
        for _ in range(2):
            self.assertIn("result", self.recruit(c))
        d, e = self.activate(a.run), self.activate(a.run)
        self.wake(c, b, wb)
        self.wake(c, a, wa)
        for leaving, target in [(d, b), (e, a)]:
            self.call(leaving, "retire")
            self.assertIsNone(self.c.launch(a.run, optional=True))
            self.c.retired(leaving)
            self.assertEqual(self.recruit(c)["error"]["code"], "LIMIT")
            restored = self.c.launch(a.run)
            self.assertEqual(restored.member, target.member)
            self.assertIsNone(self.c.launch(a.run, optional=True))
            self.c.ready(restored, "cid", restored.checkpoint.session_id)
        self.assertEqual(len(self.c.export(a.run)["members"]), 5)

    def test_all_waiting_deadline_wins_and_no_idle_completion(self):
        (a,) = self.team(1)
        self.wait(a)
        self.assertFalse(self.c.finish_if_idle(a.run, None))
        self.now += 120000
        with self.assertRaises(Fenced):
            self.c.launch(a.run)
        self.c.stop(a.run)
        record = self.c.export(a.run)
        self.assertEqual(record["stop_reason"], "deadline")
        self.assertIsNone(record["waits"][0]["cause"])

    def timer(self, runtime):
        c = Controller()
        run = c.create("goal", "rev", runtime.name, Timer.mode, seconds=5)
        return asyncio.run(asyncio.wait_for(supervise(c, run, runtime, Timer()), 8))

    def test_all_waiting_timer_resumes_without_inference_until_ready(self):
        record = self.timer(FakeRuntime())
        self.assertEqual(record["model_calls"], 2)
        self.assertEqual(record["stop_reason"], "turn_complete")
        self.assertEqual(record["waits"][0]["cause"], "timeout")
        self.assertEqual(record["members"][0]["lease_epoch"], 2)
        self.assertNotIn("BEFORE_TIMER", json.dumps(record))

    def test_corrupt_restore_is_never_replaced_by_a_fresh_session(self):
        class Broken(FakeRuntime):
            async def start(self, lease, client):
                if lease.checkpoint:
                    return "replacement", "different"
                return await super().start(lease, client)

        record = self.timer(Broken())
        self.assertEqual(record["model_calls"], 1)
        self.assertEqual(record["stop_reason"], "checkpoint_failed")
        self.assertEqual(record["waits"][0]["failure"], "CHECKPOINT_FAILED")
        self.assertIsNone(record["waits"][0]["resumed_ms"])

    def test_checkpoint_failure_notifies_peer_releases_claim_and_cancels_timer(self):
        a, b = self.team()
        self.call(a, "post", type="CLAIM", text="mine")
        self.call(b, "post", type="CLAIM", text="theirs")
        wid = self.wait(a, save=False)
        self.c.checkpoint_failed(a, wid)
        self.now += 1000
        self.assertIsNone(self.c.launch(a.run, optional=True))
        record = self.c.export(a.run)
        self.assertEqual(record["state"], "running")
        self.assertEqual(record["members"][0]["state"], "failed")
        self.assertIsNone(record["waits"][0]["cause"])
        self.assertEqual([n["owner"] for n in record["notes"]], [b.member])
        self.c.acknowledge(b, self.c.claim(b, recover=True))
        msg = self.c.claim(b)
        self.assertEqual(msg.kind, "failure")
        self.assertIn("CHECKPOINT_FAILED", msg.text)
        self.assertIn("result", self.recruit(b))

    def test_overlapping_tool_returns_durable_busy(self):
        (a,) = self.team(1)
        started, release = Event(), Event()

        class Slow(Controller):
            def tool(self, run, token, name, *args, **kwargs):
                if name == "members":
                    started.set()
                    release.wait(timeout=4)
                return super().tool(run, token, name, *args, **kwargs)

        async def compete():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(
                    app=member_api(Slow(self.c.clock), Timer())
                ),
                base_url=f"http://smat/runs/{a.run}/tools/",
                headers={"Authorization": "Bearer " + a.token},
            ) as client:
                other = asyncio.create_task(
                    client.post(
                        "members", json={"request_id": uuid4().hex, "arguments": {}}
                    )
                )
                self.assertTrue(await asyncio.to_thread(started.wait, 2))
                args = {"request_id": uuid4().hex, "arguments": {"duration_ms": 200}}
                reply = (await client.post("wait", json=args)).json()
                release.set()
                await other
                self.assertEqual(reply["error"]["code"], "BUSY")
                self.assertTrue(reply["error"]["retryable"])
                self.assertEqual((await client.post("wait", json=args)).json(), reply)

        asyncio.run(compete())
        self.assertEqual(self.c.export(a.run)["waits"], [])

    def test_transient_resume_uses_same_lease_without_second_wake(self):
        attempts = []

        class Flaky(FakeRuntime):
            async def start(self, lease, client):
                if lease.checkpoint:
                    attempts.append(lease)
                    if len(attempts) == 1:
                        raise OSError("transient")
                return await super().start(lease, client)

        result = self.timer(Flaky())
        self.assertEqual(attempts, [attempts[0]] * 2)
        self.assertEqual(result["stop_reason"], "turn_complete")
        self.assertEqual(result["model_calls"], 2)
        self.assertEqual(sum(e["action"] == "resume" for e in result["events"]), 1)

    def test_second_supervisor_cannot_take_over_pending_timer(self):
        async def check():
            c = Controller()
            run = c.create("goal", "rev", "fake", Timer.mode, seconds=5)
            task = asyncio.create_task(supervise(c, run, FakeRuntime(), Timer()))
            while not c.export(run)["waits"]:
                await asyncio.sleep(0.01)
            with self.assertRaises(Fenced):
                await supervise(c, run, FakeRuntime(), Timer(), recover=True)
            self.assertEqual((await task)["stop_reason"], "turn_complete")

        asyncio.run(asyncio.wait_for(check(), 8))

    def demo(self, runtime, revision):
        c = Controller()
        run = c.create(
            "Check waits",
            revision,
            runtime.name,
            ScriptedWait.mode,
            concurrent=2,
            cumulative=2,
            max_calls=10,
            seconds=60,
        )
        record = asyncio.run(supervise(c, run, runtime, ScriptedWait()))
        self.assertEqual(record["stop_reason"], "turn_complete")
        self.assertEqual(record["model_calls"], 10)
        a, b = record["members"]
        self.assertEqual([m["lease_epoch"] for m in (a, b)], [2, 1])
        self.assertTrue(
            all(m["state"] == "retired" and not m["pending"] for m in (a, b))
        )
        self.assertEqual(record["notes"][0]["text"], "SMAT_RESUME_OK")
        self.assertEqual(record["waits"][0]["cause"], "peer")
        events = [
            (e["action"], e["outcome"])
            for e in record["events"]
            if e["member_id"] == a["member_id"]
        ]
        self.assertNotIn(
            ("model", "accepted"),
            events[
                events.index(("wait", "ok")) : events.index(
                    ("ready", "active"), events.index(("resume", "reserved"))
                )
            ],
        )
        self.assertEqual(
            [o for k, o in events if k == "delivered"],
            ["kickoff", "wake", "recruitment", "dm"],
        )
        for secret in (
            "SMAT_PRIVATE_BEFORE_WAIT",
            "SMAT_WAKE_REASON",
            "SMAT_QUEUED_DM",
        ):
            self.assertNotIn(secret, json.dumps(record))
        return run

    def test_fake_peer_wake(self):
        self.demo(FakeRuntime(), "rev")

    def docker_runtime(self):
        repo = Path(__file__).resolve().parents[1]
        revision = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo, text=True
        ).strip()
        return DockerRuntime(repo, revision)

    def assert_removed(self, run):
        for args in [("ps", "-aq"), ("volume", "ls", "-q")]:
            self.assertFalse(docker(*args, "--filter", "label=smat.run=" + run))

    @unittest.skipUnless(
        os.getenv("SMAT_TEST_COPILOT") == "1", "Requires Docker and Node 24"
    )
    def test_real_copilot_wake_and_dm(self):
        runtime = self.docker_runtime()
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, SMAT_ARCHIVES_DIR=tmp),
        ):
            self.assert_removed(self.demo(runtime, runtime.revision))

    @unittest.skipUnless(
        os.getenv("SMAT_TEST_COPILOT") == "1", "Requires Docker and Node 24"
    )
    def test_restart_after_acp_cancel_before_confirming_checkpoint(self):
        runtime = self.docker_runtime()
        c = self.c
        run = c.create("goal", runtime.revision, runtime.name, Timer.mode)
        lease = c.launch(run)

        async def interrupt():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=member_api(c, Timer())),
                base_url="http://smat",
            ) as client:
                cid, sid = await runtime.start(lease, client)
                c.ready(lease, cid, sid)
                docker("exec", cid, "touch", "/member/work/private-dirty-file")
                await runtime.deliver(c.claim(lease))
                # Leave the labelled container and volume for the next supervisor.
                runtime.pump.cancel()
                await asyncio.gather(runtime.pump, return_exceptions=True)
                runtime.dispatcher.kill()
                await runtime.dispatcher.wait()
                return cid, sid

        async def restart():
            cid, sid = await interrupt()
            self.assertEqual(c.export(run)["members"][0]["state"], "suspending")
            self.now += 1000
            restored = []

            class Inspect(DockerRuntime):
                def peer(self):
                    return type(self)(self.repo, self.revision, image=self.image)

                async def start(self, lease, client):
                    result = await super().start(lease, client)
                    docker(
                        "exec",
                        result[0],
                        "test",
                        "-f",
                        "/member/work/private-dirty-file",
                    )
                    restored.append(result)
                    return result

            record = await supervise(
                Controller(c.clock),
                run,
                Inspect(runtime.repo, runtime.revision),
                Timer(),
                recover=True,
            )
            await runtime.relay.wait()
            self.assertEqual(len(restored), 1)
            self.assertNotEqual(restored[0][0], cid)
            self.assertEqual(restored[0][1], sid)
            self.assertEqual(record["model_calls"], 2)
            self.assertEqual(record["stop_reason"], "turn_complete")
            self.assertEqual(record["waits"][0]["cause"], "timeout")

        asyncio.run(asyncio.wait_for(restart(), 45))
        self.assert_removed(run)
