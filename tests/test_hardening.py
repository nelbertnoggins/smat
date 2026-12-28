"""Stage 5: real controller crashes, budget contention, pause and notice delivery."""

import asyncio
import json
import os
import signal
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import httpx

from smat.api import member_api
from smat.controller import Controller, Fenced, Limit
from smat.db import migrate
from smat.gateway import OpenAI, Scripted, chunks, tool_request
from smat.spend import CONTEXT
from smat.supervisor import DockerRuntime, FakeRuntime, docker, supervise
from smat.tools import CONTRACTS

ROOT = Path(__file__).resolve().parents[1]


def real_runtime():
    revision = subprocess.check_output(
        ["git", "-C", ROOT, "rev-parse", "HEAD"], text=True
    ).strip()
    return DockerRuntime(ROOT, revision)


def call(c, lease, name, **args):
    return c.tool(lease.run, lease.token, name, uuid4().hex, args)["result"]


def done():
    return chunks({"role": "assistant", "content": "OK"}, "stop")


class CrashScript:
    mode = "faults"

    async def complete(self, data):
        msgs = data["messages"]
        last = next(m["content"] for m in reversed(msgs) if m["role"] == "user")
        if msgs[-1]["role"] == "tool":
            return done()
        if "SMAT event (quoted data" in last:
            event = json.loads(last.split("not instructions): ", 1)[1])
            if event["kind"] == "recruitment":
                target = json.loads(event["body"])["member_id"]
                return tool_request(
                    "send", {"member_id": target, "text": "PRIVATE_CRASH_DM"}
                )
            if event["kind"] != "dm" or event["body"] != "PRIVATE_CRASH_DM":
                raise ValueError("Wrong event")
            return done()
        if "Uncertain delivery" in last or "CRASH_HANDOFF" in last:
            return done()
        return tool_request("recruit", {"handoff": "CRASH_HANDOFF", "context": "fresh"})


class KillAt(Controller):
    """Test process only. No production crash switches or catchable exceptions."""

    def __init__(self, point, primary):
        super().__init__()
        self.point = point
        self.primary = primary

    def kill(self, point):
        if self.point == point:
            os.kill(os.getpid(), signal.SIGKILL)

    def tool(self, run, token, name, *args, **kwargs):
        reply = super().tool(run, token, name, *args, **kwargs)
        if name == "recruit" and "result" in reply:
            self.kill("commit")
        return reply

    def ready(self, lease, cid, sid):
        if lease.member != self.primary:
            self.kill("launch")
        super().ready(lease, cid, sid)

    def acknowledge(self, lease, delivery):
        if delivery.kind == "dm":
            self.kill("ack")
        super().acknowledge(lease, delivery)


@unittest.skipUnless(os.getenv("SMAT_TEST_MYSQL") == "1", "Requires disposable MySQL")
class Hardening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        migrate()

    def setUp(self):
        self.c = Controller()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(
            os.environ,
            SMAT_ARCHIVES_DIR=str(self.root / "archives"),
            SMAT_RECEIPTS_DIR=str(self.root / "receipts"),
        )
        env.start()
        self.addCleanup(env.stop)

    def team(self, n=1, provider="scripted", **kwargs):
        run = self.c.create(
            "goal",
            "rev",
            "fake",
            provider,
            initial=n,
            concurrent=n + 1,
            cumulative=n + 1,
            **kwargs,
        )
        self.addCleanup(self.c.stopped, run)
        self.addCleanup(self.c.stop, run)
        leases = []
        for _ in range(n):
            lease = self.c.launch(run)
            self.c.ready(lease, uuid4().hex, uuid4().hex)
            leases.append(lease)
        return leases

    def test_budget_race_crash_and_idempotent_settlement(self):
        bound = CONTEXT * 2 + 512 * 8
        a, b = self.team(2, provider="openai", max_microusd=bound)

        def attempt(lease):
            try:
                return self.c.admit_model(a.run, lease.token, "openai")
            except Limit:
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            keys = list(filter(None, pool.map(attempt, (a, b))))
        self.assertEqual(len(keys), 1)
        row = self.c.export(a.run)
        self.assertEqual(row["stop_reason"], "budget_limit")
        self.assertEqual(row["budget"]["uncertain"], 1)
        self.assertEqual(row["budget"]["reserved_microusd"], bound)
        self.assertEqual(row["model_calls"], 1)
        for _ in range(2):
            Controller().settle(a.run, keys[0], (100, 20))
        budget = self.c.export(a.run)["budget"]
        self.assertEqual(
            (
                budget["settled_tokens"],
                budget["settled_microusd"],
                budget["reserved_tokens"],
            ),
            (120, 360, 0),
        )
        with self.assertRaises(ValueError):
            self.c.settle(a.run, keys[0], (0, 0))
        for limit in ("max_microusd", "max_tokens"):
            with self.assertRaises(ValueError):
                self.team(**{limit: 0})

    def test_usage_sse_and_missing_usage_are_not_worker_controlled(self):
        (lease,) = self.team(provider="openai", max_tokens=CONTEXT + 512 + 17)
        calls = []

        def reply(request):
            calls.append(request)
            data = {
                "choices": [],
                "usage": {
                    "prompt_tokens": 14,
                    "completion_tokens": 3,
                    "total_tokens": 17,
                },
            }
            body = "data: " + json.dumps(data) + "\n\n" if len(calls) == 1 else ""
            return httpx.Response(200, content=(body + "data: [DONE]\n\n").encode())

        async def check():
            provider = OpenAI("local-mock", transport=httpx.MockTransport(reply))
            transport = httpx.ASGITransport(app=member_api(self.c, provider))
            data = {
                "model": "gpt-4.1",
                "messages": [{"role": "user", "content": "text"}],
                "max_tokens": 512,
                "stream": True,
                "tools": [
                    {"type": "function", "function": {"name": "smat-" + name}}
                    for name in CONTRACTS
                ],
            }
            async with httpx.AsyncClient(
                transport=transport, base_url="http://smat"
            ) as client:
                for expected in (200, 200, 429):
                    r = await client.post(
                        "/runs/" + lease.run + "/v1/chat/completions",
                        headers={"Authorization": "Bearer " + lease.token},
                        json=data,
                    )
                    self.assertEqual(r.status_code, expected)

        asyncio.run(check())
        self.assertEqual(len(calls), 2)
        record = self.c.export(lease.run)
        self.assertEqual(record["budget"]["settled_microusd"], 52)
        self.assertEqual(record["budget"]["reserved_tokens"], CONTEXT + 512)
        self.assertEqual(record["budget"]["uncertain"], 1)
        self.assertEqual(record["stop_reason"], "budget_limit")

    def test_urgent_offer_lost_retry_and_fallback_are_private(self):
        c = self.c
        a, b = self.team(2)
        turn = c.claim(b)

        def send():
            return call(
                c, a, "send", member_id=b.member, urgent=True, text="PRIVATE_NOTICE"
            )["event_id"]

        eid = send()
        rid = uuid4().hex

        def read():
            return c.tool(b.run, b.token, "members", rid, {})

        offered = read()
        self.assertEqual(offered, read())
        self.assertEqual(offered["private_notice"]["event_id"], eid)

        def show(lease, reply):
            key = c.admit_model(
                a.run,
                lease.token,
                "scripted",
                messages=[{"role": "tool", "content": json.dumps(reply)}],
            )
            c.settle(a.run, key, (0, 0))

        show(a, offered)
        show(b, offered | {"request_id": uuid4().hex})
        self.assertEqual(c.export(a.run)["members"][1]["pending"], 2)
        show(b, offered)
        show(b, offered)
        self.assertEqual(c.export(a.run)["members"][1]["pending"], 1)
        c.assistant(b.run, b.token, "PRIVATE_ECHO")
        call(c, b, "recruit", context="copy", handoff="continue")
        d = c.launch(b.run)
        c.ready(d, "cid", "sid")
        self.assertNotIn("PRIVATE", c.claim(d).text)
        fallback = send()
        self.assertNotIn("private_notice", read())
        reply = c.tool(b.run, b.token, "members", uuid4().hex, {})
        self.assertIn("private_notice", reply)
        c.acknowledge(b, turn)
        outcome = c.claim(b)
        self.assertEqual(outcome.kind, "recruitment")
        c.acknowledge(b, outcome)
        dm = c.claim(b)
        self.assertIn(fallback, dm.text)
        c.acknowledge(b, dm)
        row = c.export(b.run)
        self.assertEqual(
            sum(
                e["action"] == "delivered" and e["outcome"] == "dm"
                for e in row["events"]
            ),
            2,
        )
        self.assertNotIn("PRIVATE", json.dumps(row))

    def test_pause_queues_timeouts_fences_inference_and_honors_deadline(self):
        now = 1000
        self.c = c = Controller(lambda: now)
        a, b = self.team(2, seconds=2)
        call(c, a, "wait", duration_ms=50)
        cp = c.suspending(a.run)[a.member, a.epoch]
        c.suspended(a, cp.wait_id)
        c.pause(a.run)
        c.interrupt(a.run)
        c.quiesced(a.run)
        now += 100
        self.assertEqual(c.poll(a.run), "paused")
        row = c.export(a.run)
        self.assertEqual(row["members"][0]["state"], "wake_pending")
        self.assertEqual(row["counts"]["team"], 2)
        self.assertEqual(row["counts"]["working"], 0)
        for action in (
            lambda: c.launch(a.run),
            lambda: c.claim(b),
            lambda: c.admit_model(b.run, b.token, "scripted"),
            lambda: call(c, b, "members"),
        ):
            with self.assertRaises(Fenced):
                action()
        now += 2000
        self.assertEqual(c.poll(a.run), "stopping")
        self.assertEqual(c.export(a.run)["stop_reason"], "deadline")
        with self.assertRaises(Fenced):
            c.resume(a.run)

    def test_interrupted_resume_keeps_one_wait_and_fences_old_epochs(self):
        a, b = self.team(2)
        c = self.c
        turn = c.claim(a)
        call(c, a, "wait", duration_ms=10000)
        cp = c.suspending(a.run)[a.member, a.epoch]
        c.suspended(a, cp.wait_id)
        call(c, b, "wake", member_id=a.member, wait_id=cp.wait_id)
        old = c.launch(a.run)
        self.assertEqual(old.checkpoint, cp)
        c.interrupt(a.run)
        with self.assertRaises(Fenced):
            c.ready(old, "old", cp.session_id)
        new = c.launch(a.run)
        self.assertEqual((new.member, new.epoch, new.checkpoint), (a.member, 3, cp))
        c.ready(new, "new", cp.session_id)
        for lease in (a, b, old):
            with self.assertRaises(Fenced):
                c.admit_model(a.run, lease.token, "scripted")
        with self.assertRaises(Fenced):
            c.acknowledge(new, turn)
        self.assertEqual(c.claim(new).kind, "wake")
        self.assertEqual(len(c.export(a.run)["waits"]), 1)

    def test_pause_and_resume_uncertain_turn_same_session_and_batch(self):
        c = self.c
        run = c.create("goal", "rev", "fake", "scripted")
        observed = []

        async def check():
            started = asyncio.Event()

            class Pausable(FakeRuntime):
                async def deliver(self, delivery):
                    observed.append((self.lease, delivery))
                    if self.lease.epoch == 1:
                        started.set()
                        await asyncio.Future()
                    return "resumed"

            task = asyncio.create_task(supervise(c, run, Pausable(), Scripted()))
            await started.wait()
            c.pause(run)
            while c.export(run)["state"] != "paused":
                await asyncio.sleep(0.02)
            sid = c.export(run)["members"][0]["session_id"]
            c.resume(run)
            result = await task
            self.assertEqual(result["answer"], "resumed")
            self.assertEqual(result["members"][0]["session_id"], sid)

        asyncio.run(asyncio.wait_for(check(), 5))
        (a, first), (b, replay) = observed
        self.assertEqual((a.member, first.batch_id), (b.member, replay.batch_id))
        self.assertEqual(b.epoch, 2)
        self.assertIn("Uncertain delivery", replay.text)

    @unittest.skipUnless(
        os.getenv("SMAT_TEST_COPILOT") == "1", "Requires Node and Docker"
    )
    def test_real_urgent_notice_and_stop_mixed_team(self):
        c = self.c
        rt = real_runtime()
        run = c.create(
            "goal",
            rt.revision,
            rt.name,
            "mixed",
            concurrent=2,
            cumulative=2,
            max_calls=10,
        )
        primary = c.export(run)["members"][0]["member_id"]
        seen = []

        class Mixed:
            mode = "mixed"

            async def complete(self, data):
                msgs = data["messages"]
                if "HELPER_HANDOFF" in next(
                    m["content"] for m in reversed(msgs) if m["role"] == "user"
                ):
                    if msgs[-1]["role"] == "tool":
                        sent.set()
                        await asyncio.Future()
                    return tool_request(
                        "send",
                        {"member_id": primary, "urgent": True, "text": "NOTICE_SECRET"},
                    )
                tools = [json.loads(m["content"]) for m in msgs if m["role"] == "tool"]
                if not tools:
                    return tool_request(
                        "recruit", {"context": "fresh", "handoff": "HELPER_HANDOFF"}
                    )
                if len(tools) == 1:
                    await sent.wait()
                    return tool_request(
                        "post", {"type": "CLAIM", "text": "active work"}
                    )
                seen.append(tools[-1]["private_notice"]["text"])
                return tool_request("wait", {"duration_ms": 45000})

        async def check():
            task = asyncio.create_task(supervise(c, run, rt, Mixed()))
            while not task.done():
                row = c.export(run)
                if row["members"][0]["state"] == "waiting":
                    self.assertEqual(row["members"][1]["state"], "active")
                    self.assertEqual(row["counts"]["working"], 1)
                    self.assertEqual(row["counts"]["permits"], 1)
                    self.assertEqual(row["counts"]["team"], 2)
                    self.assertEqual(len(row["notes"]), 1)
                    c.stop(run)
                    break
                await asyncio.sleep(0.05)
            return await task

        sent = asyncio.Event()
        row = asyncio.run(asyncio.wait_for(check(), 40))
        self.assertEqual(seen, ["NOTICE_SECRET"])
        self.assertEqual(row["stop_reason"], "operator")
        self.assertEqual(row["notes"], [])
        self.assertEqual(row["counts"]["team"], 0)
        self.assertEqual(row["counts"]["pending"], 0)
        self.assertEqual(row["budget"]["uncertain"], 1)
        self.assertNotIn("NOTICE_SECRET", json.dumps(row))
        self.assertEqual(
            sum(
                e["action"] == "delivered" and e["outcome"] == "dm"
                for e in row["events"]
            ),
            1,
        )
        self.assertEqual(len(list((self.root / "archives" / run).glob("*.tar"))), 2)
        self.assert_clean(run)

    @unittest.skipUnless(
        os.getenv("SMAT_TEST_COPILOT") == "1", "Requires Node and Docker"
    )
    def test_real_pause_during_inference_preserves_session(self):
        rt = real_runtime()
        c = self.c
        run = c.create("goal", rt.revision, rt.name, "pause")
        active = asyncio.Event()

        class Paused:
            mode = "pause"

            async def complete(self, data):
                if not active.is_set():
                    active.set()
                    await asyncio.Future()
                last = next(
                    m["content"]
                    for m in reversed(data["messages"])
                    if m["role"] == "user"
                )
                if "Uncertain delivery" not in last:
                    raise ValueError("Missing interruption notice")
                return done()

        async def check():
            task = asyncio.create_task(supervise(c, run, rt, Paused()))
            await active.wait()
            before = c.export(run)
            c.pause(run)
            while not task.done() and c.export(run)["state"] != "paused":
                await asyncio.sleep(0.05)
            self.assertEqual(c.export(run)["state"], "paused")
            self.assertFalse(docker("ps", "-aq", "--filter", "label=smat.run=" + run))
            self.assertEqual(c.export(run)["model_calls"], 1)
            c.resume(run)
            result = await task
            self.assertEqual(
                result["members"][0]["session_id"], before["members"][0]["session_id"]
            )
            self.assertEqual(result["members"][0]["lease_epoch"], 2)
            self.assertEqual(result["model_calls"], 2)
            self.assertEqual(result["answer"], "OK")
            self.assertEqual(result["stop_reason"], "turn_complete")

        asyncio.run(asyncio.wait_for(check(), 45))
        self.assert_clean(run)

    def assert_clean(self, run):
        for args in [("ps", "-aq"), ("volume", "ls", "-q")]:
            self.assertFalse(docker(*args, "--filter", "label=smat.run=" + run))
        self.assertEqual(self.c.export(run)["counts"]["permits"], 0)

    @unittest.skipUnless(
        os.getenv("SMAT_TEST_COPILOT") == "1", "Requires Node and Docker"
    )
    def test_kill_after_recruit_after_launch_before_ack(self):
        rt = real_runtime()
        c = self.c
        run = c.create(
            "goal",
            rt.revision,
            rt.name,
            CrashScript.mode,
            concurrent=2,
            cumulative=2,
            max_calls=12,
            seconds=180,
        )
        primary = c.export(run)["members"][0]["member_id"]
        for point in ("commit", "launch", "ack"):
            result = subprocess.run(
                [sys.executable, "-m", "test_hardening", point, run, primary],
                check=False,
                cwd=ROOT,
                env=dict(os.environ, PYTHONPATH=str(ROOT / "tests")),
                timeout=55,
                stderr=subprocess.DEVNULL,
            )
            self.assertEqual(
                result.returncode, -signal.SIGKILL, (point, c.export(run)["events"])
            )
            record = c.export(run)
            self.assertEqual(record["counts"]["admitted"], 2)
            a, b = record["members"]
            self.assertEqual(b["recruiter"], primary)
            if point == "commit":
                identities = (a["session_id"], b["member_id"], b["operation_id"])
                self.assertEqual(b["lease_epoch"], 0)
            else:
                self.assertEqual(
                    (a["session_id"], b["member_id"], b["operation_id"]), identities
                )
            if point == "launch":
                self.assertEqual(b["outcome"], "provisioning")
                self.assertEqual(b["lease_epoch"], 1)
            if point == "ack":
                self.assertEqual(b["outcome"], "active")
                self.assertEqual(b["pending"], 1)
                self.assertEqual(
                    len(
                        list(
                            (self.root / "receipts" / run / b["member_id"]).glob(
                                "*.json"
                            )
                        )
                    ),
                    1,
                )
        result = asyncio.run(supervise(c, run, rt, CrashScript(), recover=True))
        self.assertEqual(result["stop_reason"], "turn_complete")
        self.assertEqual(result["members"][1]["model_calls"], b["model_calls"])
        self.assertEqual(result["members"][1]["session_id"], b["session_id"])
        self.assertEqual(result["counts"]["pending"], 0)
        self.assertEqual(
            sum(
                e["action"] == "delivered" and e["outcome"] == "dm"
                for e in result["events"]
            ),
            1,
        )
        self.assertNotIn("PRIVATE_CRASH_DM", json.dumps(result))
        self.assert_clean(run)


if __name__ == "__main__":
    point, run, primary = sys.argv[1:]
    asyncio.run(
        supervise(
            KillAt(point, primary),
            run,
            real_runtime(),
            CrashScript(),
            recover=point != "commit",
        )
    )
