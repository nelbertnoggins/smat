"""Stage 1 requires real MySQL/InnoDB for lock and collation behavior."""

import asyncio
import json
import os
import subprocess
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import httpx

from smat.api import member_api
from smat.controller import Controller, Fenced
from smat.db import migrate, transaction
from smat.gateway import OpenAI, Scripted
from smat.supervisor import DockerRuntime, FakeRuntime, supervise
from smat.tools import CONTRACTS


class Clock:
    now = 1000

    def __call__(self):
        return self.now


class Spy(Scripted):
    def __init__(self):
        self.calls = 0

    async def complete(self, data):
        self.calls += 1
        return await super().complete(data)


def model_request():
    return {
        "messages": [{"role": "user", "content": "hello"}],
        "model": "gpt-4.1",
        "stream": True,
        "max_tokens": 512,
        "tools": [
            {"type": "function", "function": {"name": "smat-" + t}} for t in CONTRACTS
        ],
    }


@unittest.skipUnless(
    os.getenv("SMAT_TEST_MYSQL") == "1",
    "Set SMAT_TEST_MYSQL=1 for disposable MySQL tests",
)
class SingleWorker(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        migrate()
        migrate()

    async def asyncSetUp(self):
        self.clock = Clock()
        self.c = Controller(self.clock)
        self.provider = Spy()
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=member_api(self.c, self.provider)),
            base_url="http://smat",
        )
        self.addAsyncCleanup(self.client.aclose)

    def active(self, **kwargs):
        run = self.c.create("goal", "rev", "fake", "scripted", **kwargs)
        lease = self.c.launch(run)
        self.c.ready(lease, "cid", "sid")
        self.addCleanup(self.c.stopped, run)
        self.addCleanup(self.c.stop, run)
        return lease

    async def send(self, run, token, path, body):
        headers = {"Authorization": "Bearer " + token} if token else {}
        return await self.client.post("/runs/" + run + path, json=body, headers=headers)

    async def test_board_round_trip_and_export(self):
        run = self.c.create("goal", "rev", "fake", "scripted")
        runtime = FakeRuntime()
        result = await supervise(self.c, run, runtime, self.provider)
        self.assertEqual(result, Controller().export(run))
        self.assertEqual(result["state"], "stopped")
        self.assertEqual(result["stop_reason"], "turn_complete")
        self.assertEqual(result["answer"], "SMAT_BOARD_OK")
        self.assertEqual(result["model_calls"], 3)
        self.assertEqual(len(result["notes"]), 1)
        self.assertEqual(result["members"][0]["state"], "stopped")
        self.assertNotIn(runtime.lease.token, json.dumps(result))
        self.assertNotIn(result["notes"][0]["text"], json.dumps(result["events"]))

    async def test_pre_ready_wrong_run_unknown_expired_and_stopped_leases(self):
        lease = self.active(seconds=1)
        other = self.active()
        run = self.c.create("goal", "rev", "fake", "scripted")
        pending = self.c.launch(run)
        with self.assertRaises(Fenced):
            self.c.launch(run)

        async def denied(run, token):
            for path, body in [
                (
                    "/tools/search",
                    {"request_id": uuid4().hex, "arguments": {"query": "x"}},
                ),
                (
                    "/tools/post",
                    {
                        "request_id": uuid4().hex,
                        "arguments": {"type": "FACT", "text": "x"},
                    },
                ),
                ("/v1/chat/completions", model_request()),
            ]:
                reply = await self.send(run, token, path, body)
                self.assertEqual(reply.status_code, 403, reply.text)

        await denied(run, pending.token)
        self.c.stop(run)
        with self.assertRaises(Fenced):
            self.c.ready(pending, "cid", "sid")
        self.c.stopped(run)
        await denied(lease.run, None)
        await denied(lease.run, "1." + "0" * 64)
        await denied(other.run, lease.token)
        with transaction() as cur:
            cur.execute(
                "UPDATE members SET lease_epoch=lease_epoch+1 WHERE run_id=%s",
                (other.run,),
            )
        await denied(other.run, other.token)
        self.clock.now += 1000
        await denied(lease.run, lease.token)
        self.c.stop(other.run)
        await denied(other.run, other.token)
        self.assertEqual(self.provider.calls, 0)
        self.assertEqual(self.c.export(lease.run)["notes"], [])

    async def test_post_retries_and_rejections_are_durable(self):
        lease = self.active()
        key = uuid4().hex
        args = {"type": "FACT", "text": "note"}

        def post():
            return Controller(self.clock).tool(
                lease.run, lease.token, "post", key, args
            )

        with ThreadPoolExecutor(max_workers=4) as pool:
            replies = list(pool.map(lambda _: post(), range(4)))
        self.assertEqual(replies, [replies[0]] * 4)
        self.assertEqual(len(self.c.export(lease.run)["notes"]), 1)
        args["text"] = "changed"
        self.assertEqual(post()["error"]["code"], "REQUEST_CONFLICT")
        for bad in [
            {"type": "RETIRE"},
            {"text": " "},
            {"text": "a" * 2049},
            {"member_id": "spoof"},
            {"detail": "x" * 8193},
        ]:
            key = uuid4().hex
            args = {"type": "FACT", "text": "test"} | bad
            rejected = post()
            self.assertEqual(rejected["error"]["code"], "INVALID_NOTE")
            self.assertEqual(rejected, post())
            args = {"type": "FACT", "text": "corrected"}
            self.assertEqual(post()["error"]["code"], "REQUEST_CONFLICT")
        self.assertEqual(len(self.c.export(lease.run)["notes"]), 1)

    async def test_current_notes_are_scoped_before_pagination(self):
        a, b = self.active(), self.active()

        def call(lease, tool, **args):
            return self.c.tool(lease.run, lease.token, tool, uuid4().hex, args)

        def add(lease, text, kind="FACT"):
            return call(lease, "post", text=text, type=kind, detail="extra")["result"][
                "note_id"
            ]

        first = add(a, "30%_off&more")
        hidden = add(b, "30%_off&more")
        add(a, "30X_off&more")
        second = add(a, "30%_off&more", "CLAIM")

        def page(**kwargs):
            return call(a, "search", query=r"30%_off\&more", limit=1, **kwargs)[
                "result"
            ]

        self.assertEqual(page()["next_cursor"], first)
        self.assertNotIn("detail", page()["notes"][0])
        end = page(cursor=first)
        self.assertEqual(end["notes"][0]["note_id"], second)
        self.assertEqual(end["notes"][0]["owner"], a.member)
        self.assertIsNone(end["next_cursor"])
        self.assertEqual(
            call(a, "search", note_id=first)["result"]["notes"][0]["detail"], "extra"
        )
        self.assertFalse(call(a, "search", note_id=hidden)["result"]["notes"])
        for args in [
            {},
            {"query": "a|"},
            {"query": "a", "limit": 0},
            {"query": "a", "cursor": hidden},
            {"query": "a", "run_id": b.run},
        ]:
            self.assertEqual(
                call(a, "search", **args)["error"]["code"], "INVALID_QUERY"
            )
        self.c.stop(a.run)
        self.assertEqual(len(self.c.export(a.run)["notes"]), 2)
        with transaction() as cur:
            cur.execute(
                "SELECT cause FROM revisions WHERE run_id=%s AND note_id=%s ORDER BY version",
                (a.run, second),
            )
            self.assertEqual([r["cause"] for r in cur.fetchall()], ["post", "stop"])

    async def test_one_model_slot_under_contention_and_invalid_requests(self):
        lease = self.active(max_calls=1)

        async def call(**overrides):
            return await self.send(
                lease.run,
                lease.token,
                "/v1/chat/completions",
                model_request() | overrides,
            )

        for overrides in [
            {"model": "alternate"},
            {"n": 2},
            {"max_tokens": 513},
            {"max_tokens": 0},
            {"tools": []},
            {"messages": [{"role": "user", "content": [{"type": "image_url"}]}]},
            {"messages": [{"role": "user", "content": "a" * 131072}]},
        ]:
            self.assertIn((await call(**overrides)).status_code, (400, 413, 422))
        self.assertEqual(self.provider.calls, 0)
        responses = await asyncio.gather(call(), call(), call())
        self.assertEqual(sorted(r.status_code for r in responses), [200, 403, 429])
        self.assertEqual(self.provider.calls, 1)
        self.assertEqual(self.c.export(lease.run)["model_calls"], 1)

    async def test_live_adapter_only_forwards_bounded_payload_to_fixed_origin(self):
        calls = []

        def respond(request):
            calls.append(request)
            return httpx.Response(200, content=b"data: [DONE]\n\n")

        provider = OpenAI("test-provider-key", transport=httpx.MockTransport(respond))
        run = self.c.create("goal", "rev", "copilot", "openai")
        lease = self.c.launch(run)
        self.c.ready(lease, "cid", "sid")
        self.addCleanup(self.c.stopped, run)
        self.addCleanup(self.c.stop, run)
        path = "/runs/" + run + "/v1/chat/completions"
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=member_api(self.c, provider)),
            base_url="http://smat",
        ) as client:
            reply = await client.post(path, json=model_request())
            self.assertEqual(reply.status_code, 403)
            self.assertFalse(calls)
            reply = await client.post(
                path,
                headers={
                    "Authorization": "Bearer " + lease.token,
                    "X-Untrusted": "example",
                },
                json=model_request(),
            )
            self.assertEqual(reply.status_code, 200)
        self.assertEqual(len(calls), 1)
        req = calls[0]
        self.assertEqual(str(req.url), "https://api.openai.com/v1/chat/completions")
        self.assertEqual(req.headers["Authorization"], "Bearer test-provider-key")
        self.assertNotIn("x-untrusted", req.headers)
        self.assertNotIn(lease.token, req.content.decode())
        self.assertNotIn("test-provider-key", json.dumps(self.c.export(run)))
        self.assertEqual(json.loads(req.content)["max_tokens"], 512)

    async def test_exhaustion_stops_instead_of_retrying_until_deadline(self):
        run = self.c.create("goal", "rev", "fake", "scripted", max_calls=1)
        result = await supervise(self.c, run, FakeRuntime(), self.provider)
        self.assertEqual(result["model_calls"], 1)
        self.assertEqual(result["state"], "stopped")
        self.assertEqual(result["stop_reason"], "model_limit")
        self.assertEqual(self.provider.calls, 1)

    async def test_operator_stop_fences_before_cleanup(self):
        c = self.c
        run = c.create("goal", "rev", "fake", "scripted")
        observed = []

        class Blocked(FakeRuntime):
            async def prompt(self, goal):
                Controller(c.clock).stop(run)
                await asyncio.Future()

            async def remove(self):
                observed.append(c.export(run)["state"])
                try:
                    c.admit_model(run, self.lease.token, "scripted")
                except Fenced:
                    observed.append("fenced")

        result = await asyncio.wait_for(supervise(c, run, Blocked(), self.provider), 3)
        self.assertEqual(observed, ["stopping", "fenced"])
        self.assertEqual(result["state"], "stopped")
        self.assertEqual(result["stop_reason"], "operator")

    async def test_deadline_before_launch_and_during_prompt(self):
        clock = self.clock

        class Late(FakeRuntime):
            async def prompt(self, goal):
                clock.now += 1000
                return "too late"

        for already_expired in (True, False):
            run = self.c.create("goal", "rev", "fake", "scripted", seconds=1)
            if already_expired:
                clock.now += 1000
            result = await supervise(self.c, run, Late(), self.provider)
            self.assertIsNone(result["answer"])
            self.assertEqual(result["state"], "stopped")
            self.assertEqual(result["stop_reason"], "deadline")
            self.assertEqual(self.provider.calls, 0)

    async def test_failed_cleanup_is_not_a_confirmed_stop(self):
        class Broken(FakeRuntime):
            async def start(self, lease, client):
                raise RuntimeError("provisioning")

            async def remove(self):
                raise RuntimeError("cleanup")

        run = self.c.create("goal", "rev", "fake", "scripted")
        with self.assertRaisesRegex(RuntimeError, "cleanup"):
            await supervise(self.c, run, Broken(), self.provider)
        self.assertEqual(self.c.export(run)["state"], "stopping")
        self.c.stopped(run)

    @unittest.skipUnless(
        os.getenv("SMAT_TEST_COPILOT") == "1", "Requires local Docker image and Node 24"
    )
    async def test_real_copilot(self):
        repo = Path(__file__).resolve().parents[1]
        rev = (
            await asyncio.to_thread(
                subprocess.check_output,
                ["git", "-C", repo, "rev-parse", "HEAD"],
                text=True,
            )
        ).strip()
        runtime = DockerRuntime(repo, rev)
        c = Controller()
        run = c.create("Test the board.", rev, runtime.name, "scripted", seconds=45)
        data = await supervise(c, run, runtime, self.provider)
        self.assertEqual(data["answer"], "SMAT_BOARD_OK")
        self.assertEqual(data["model_calls"], 3)
        self.assertEqual(data["state"], "stopped")
        for args in [("ps", "-aq"), ("volume", "ls", "-q")]:
            self.assertFalse(
                await asyncio.to_thread(
                    subprocess.check_output,
                    ["docker", *args, "--filter", "label=smat.run=" + run],
                )
            )
