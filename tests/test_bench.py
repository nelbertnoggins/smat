"""Shared workspace mechanics; opt-in disposable Docker jobs, never inference."""

import base64
import hashlib
import io
import json
import os
import socket
import socketserver
import subprocess
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import uuid4

import test_tasks

from probes.harness.dependency_test import sample
from smat import bench, jobs, publication, tooling
from smat.acquisition import Acquisition, Origins, Tooling
from smat.db import migrate
from smat.runner import host, prefix as encoding
from smat.workspaces import Task, git


class Boundary(test_tasks.Fixture):
    def test_pid_usage_is_best_effort_and_never_invents_zeroes(self):
        with patch.object(host.subprocess, "run") as probe:
            probe.return_value.stdout = b"limit 4096\ndenied 3\npeak unavailable\n"
            self.assertEqual(host.pid_usage("id"), {"limit": 4096, "peak": None, "denied": 3})
            probe.side_effect = subprocess.TimeoutExpired("docker", 2)
            self.assertEqual(host.pid_usage("id"), {"limit": None, "peak": None, "denied": None})

    def test_experimental_bridge_is_operator_pinned_and_excludes_tooling(self):
        network = "b" * 64
        settings = dict(network="bridge", bridge=network, runner="sha256:" + "1" * 64)
        for change in (
            dict(network="offline"), dict(network="public"), dict(bridge=None),
            dict(bridge="host"), dict(runner=None), dict(tooling=Tooling(install=True)),
            dict(tooling=Tooling(acquire=True)), dict(tooling=Tooling(reuse=True)),
            dict(web=({"kind": "web"},)),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                Task.new(self.work, self.home, **(settings | change))
        with self.assertRaises(ValueError):
            bench.Execute(command="true", bridge=network)
        command = dict(command="true", cwd=".", seconds=1, capture=False)
        with patch.object(host, "disposable") as create:
            for broker, request, size in (
                (None, network, 0), (network, None, 0), (network, "c" * 64, 0),
                (network, network, 1),
            ):
                with self.assertRaises(ValueError):
                    host.execute(None, None, command | {"bridge": request}, size=size, bridge=broker)
            create.assert_not_called()

    def test_bridge_must_be_dedicated_local_and_external(self):
        bridge = "b" * 64
        row = dict(Id=bridge, Driver="bridge", Scope="local", Internal=False,
                   Name="trial", Labels={"org.smat.experimental": "bridge"}, Containers={})
        with patch.object(host, "docker", return_value=json.dumps([row])) as docker:
            host.check_bridge(bridge, startup=True)
            for change in (
                dict(Id="a" * 64), dict(Driver="host"), dict(Scope="swarm"),
                dict(Internal=True), dict(Name="bridge"), dict(Labels=None),
                dict(Containers={"app": {}}),
            ):
                docker.return_value = json.dumps([row | change])
                with self.subTest(change=change), self.assertRaises(ValueError):
                    host.check_bridge(bridge, startup=True)

    def test_bridge_identity_requires_matching_grant_and_readiness(self):
        image, bridge = "sha256:" + "a" * 64, "b" * 64
        for announced, requested, response, valid in (
            ("", None, None, True),
            ("", bridge, None, False),
            ("/" + bridge, None, None, False),
            ("/" + bridge, "c" * 64, None, False),
            ("/" + bridge, bridge, "failed", False),
            ("/" + bridge, bridge, "ready", True),
            ("/" + bridge + "/", None, None, False),
        ):
            with self.subTest(announced=announced, requested=requested, response=response), \
                    patch.object(jobs.socket, "socket") as client:
                sock = client.return_value.__enter__.return_value
                lines = [(image + announced + "\n").encode()]
                if response:
                    lines.append(host.frame({"state": response}))
                sock.makefile.return_value = io.BytesIO(b"".join(lines))
                if valid:
                    self.assertEqual(jobs.identify(requested), image)
                else:
                    with self.assertRaises(ValueError):
                        jobs.identify(requested)
                if response:
                    sock.sendall.assert_called_once_with(host.frame({"check_bridge": bridge}))
                else:
                    sock.sendall.assert_not_called()

    def test_binary_broker_frames(self):
        payload = b"\n\x00\xff" * 65536
        header = host.frame({"capture": False}, len(payload))
        stream = io.BytesIO(header + payload + b'0 {}\n')
        line, size = host.receive(stream.readline())
        self.assertEqual(line, b'{"capture": false}\n')
        self.assertEqual(b"".join(host.chunks(stream, size)), payload)
        self.assertEqual(host.receive(stream.readline()), (b'{}\n', 0))
        for invalid in (
            b"-1 {}\n", b"0 {}", b"00000000000 {}\n",
            str(host.MAX_ENCODED + 1).encode() + b" {}\n",
        ):
            with self.assertRaises(ValueError):
                host.receive(invalid)
        with self.assertRaises(ValueError):
            host.frame({}, host.MAX_ENCODED + 1)
        self.assertEqual(host.receive(host.frame({}, host.MAX_ENCODED))[1], host.MAX_ENCODED)
        with self.assertRaises(ValueError):
            list(host.chunks(io.BytesIO(b"a"), 2))

    def test_aborted_stream_preserves_next_frame(self):
        first = bytes(host.CHUNK)
        for end, complete in ((b"-", False), (b"+x", True)):
            stream = io.BytesIO(b"+" + first + end + b"0 {}\n")
            sink = io.BytesIO()
            self.assertEqual(host.stage(stream, len(first) + 1, sink), complete)
            self.assertEqual(sink.getvalue(), first + (b"x" if complete else b""))
            self.assertEqual(host.receive(stream.readline()), (b"{}\n", 0))
        with self.assertRaises(ValueError):
            host.stage(io.BytesIO(b"?"), 1, None)

    def test_binary_and_install_budgets_are_independent_of_prefix_size(self):
        req = dict(url="https://dl.google.com/go/sdk.tar.gz", sha256="a" * 64)
        self.assertEqual(tooling.Acquire(**req, max_bytes=host.INPUTS).reservation, host.INPUTS)
        with self.assertRaises(ValueError):
            tooling.Acquire(**req, max_bytes=host.INPUTS + 1)
        self.assertGreater(host.MAX_ENCODED, host.INPUTS)
        self.assertEqual(host.INPUTS, 512 * tooling.MIB)
        self.assertEqual(encoding.MAX_BYTES, 1024 * tooling.MIB)
        self.assertEqual(tooling.RUN_BYTES, 4 * host.INPUTS)
        self.assertGreaterEqual(tooling.QUOTA, 2 * (host.INPUTS + host.MAX_ENCODED))
        self.assertEqual(tooling.Acquire(**req).reservation, 16 * tooling.MIB)
        self.assertEqual(tooling.Acquire(url=req["url"], metadata=True).reservation, 4 * tooling.MIB)
        job = dict(command="true", seconds=1, capture=False, cwd="",
                   install=[["a", host.INPUTS], ["b", 1]])
        with patch.object(host, "disposable") as runner, self.assertRaises(ValueError):
            host.execute(None, None, job, io.BytesIO(), host.INPUTS + 1, io.BytesIO())
        runner.assert_not_called()

    def test_metadata_broker_rejects_mixed_modes(self):
        job = {
            "inspect_metadata": [["x.json", 2]], "capture": False,
            "command": "true", "cwd": "", "seconds": 1,
        }
        with patch("smat.runner.host.disposable") as runner:
            for extra in (
                {"install": [["x.json", 2]]}, {"restore": True}, {"files": {}},
                {"capture": True}, {"inspect_metadata": [["../x", 2]]},
                {"inspect_metadata": [["x.json", 3]]},
            ):
                with self.subTest(extra=extra), self.assertRaises(ValueError):
                    host.execute(None, None, job | extra, io.BytesIO(b"{}"), 2)
            runner.assert_not_called()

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

    def test_bridge_reopen_is_pinned_but_continuation_has_no_implicit_grant(self):
        bridge = "b" * 64
        task = Task.new(self.work, self.home, runner="sha256:" + "d" * 64,
                        network="bridge", bridge=bridge)
        with self.assertRaises(ValueError):
            self.start(task, approval="manual")
        (peer,) = self.start(task)
        self.assertIn("external network access", self.prompt)
        self.assertIn("execute", task.tools)
        for name in ("acquire", "lookup", "inventory", "inspect_metadata", "install"):
            self.assertEqual(self.call(peer, name)["error"]["code"], "DENIED")
        denied = self.call(peer, "execute", {"command": "true", "environment": "d" * 32})
        self.assertEqual(denied["error"]["code"], "DENIED")
        with patch.object(jobs, "identify", return_value="sha256:" + "e" * 64) as identify:
            jobs.check_recovery(task, "stopping")
            identify.assert_not_called()
            for state in ("running", "paused", "pausing"):
                with self.assertRaises(ValueError):
                    jobs.check_recovery(task, state)
                identify.assert_called_with(bridge)
        with patch.object(jobs, "SOCKET", str(self.home / "missing")):
            failed = self.wait(peer, self.result(peer, "execute", command="true")["job"])
        self.assertEqual(failed["state"], "failed")
        self.assertEqual(failed["command_profile"], "bridge")
        self.assertNotIn("command_network", failed)
        record = self.end()
        self.assertEqual(record["task"]["workbench"]["bridge"], bridge)
        reopened = Task.reopen(self.work, self.home, record)
        self.assertEqual(reopened.config, task.config)
        new = Task.reopen(self.work, self.home, record, continuing=True)
        self.assertIsNone(new.bridge)
        self.assertNotIn("execute", new.tools)
        self.assertEqual(new.network, "offline")
        from smat.db import transaction

        with transaction() as cur:
            cur.execute("DELETE FROM trial_bridges WHERE run_id=%s", (self.run,))
        with self.assertRaises(ValueError):
            Task.reopen(self.work, self.home, record)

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
        with patch("smat.sources._chunks") as fetch:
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
                if header := self.rfile.readline(host.MAX + 12):
                    line, size = host.receive(header)
                    data = io.BytesIO(self.rfile.read(size))

                    def respond(header, parts):
                        self.wfile.write(header)
                        for part in parts:
                            self.wfile.write(part)

                    try:
                        host.serve(self.connection, self.server.image, line, data, size, respond)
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

    def test_reclaim_orphans_then_expire_only_latest_stopped_task(self):
        grants = Tooling(acquire=True)
        (peer,) = self.start(Task.new(self.work, self.home, tooling=grants))
        req = dict(url="https://pypi.org/file", sha256=hashlib.sha256(b"ok").hexdigest())
        with patch("smat.sources._chunks", return_value=[b"ok"]):
            first = self.wait(peer, self.result(peer, "acquire", **req)["job"])
            again = self.wait(peer, self.result(peer, "acquire", **req)["job"])
        self.assertEqual(first["seconds"], 300)
        self.assertEqual(again["cached_from"], first["job_id"])
        objects = tooling.store(self.task)
        objects.target("a" * 64).write_bytes(b"orphan")
        (objects.path / ".pending-crash").write_bytes(b"staging")
        with self.assertRaises(ValueError):
            tooling.reconcile(self.task, purge_run=self.run)
        self.assertEqual(tooling.reconcile(self.task)["removed_bytes"], 6)
        self.assertEqual(objects.read(req["sha256"]), b"ok")
        old = self.end()
        (peer,) = self.start(Task.reopen(self.work, self.home, old, continuing=True, tooling=grants))
        with self.assertRaises(ValueError):
            tooling.reconcile(self.task, purge_run=old["run_id"])
        self.end()
        result = tooling.reconcile(self.task, purge_run=self.run)
        self.assertEqual((result["removed_objects"], result["removed_bytes"]), (1, 2))
        self.assertFalse(list(objects.path.iterdir()))
        self.assertEqual(tooling.reconcile(self.task, purge_run=self.run)["removed_bytes"], 0)
        rows = self.c.export(old["run_id"])["task"]["workbench"]["jobs"]
        self.assertTrue(all(j["released"] and j["sha256"] == req["sha256"] for j in rows))
        # Reintroducing identical bytes must not revive expired authority.
        objects.put(req["sha256"], [b"ok"])
        from smat.db import transaction
        with transaction() as cur:
            self.assertFalse(tooling.receipts(cur, self.task, old["run_id"]))
        self.assertEqual(tooling.reconcile(self.task)["removed_objects"], 1)

    def test_grouped_jobs_confirm_only_terminal_reads_and_freeze_on_claim(self):
        a, b = self.start(Task.new(self.work, self.home, tooling=Tooling(acquire=True)), 2)
        req = {"url": "https://pypi.org/example", "metadata": True}
        self.result(b, "send", member_id=a.member, text="start")
        turn = self.c.claim(a)
        with patch("smat.jobs.start"):
            first, second = [self.result(a, "acquire", **req)["job"] for _ in range(2)]
            busy = self.call(a, "acquire", req)["error"]
            self.assertEqual(busy["code"], "BUSY")
            self.assertTrue(busy["retryable"])
            pending = self.call(a, "job", {"job": first})
            self.assertNotIn("job_read", pending)
        with patch("smat.sources._get", return_value=b"{}"):
            jobs.run_job(self.task, self.run, first)
            jobs.run_job(self.task, self.run, second)
        with patch("smat.sources._get", side_effect=tooling.sources.TransferError("Transfer timed out")):
            third = self.result(a, "acquire", **req)["job"]
            self.wait(a, third)
        read = self.call(a, "job", {"job": first})
        self.assertNotIn("job_read", self.call(a, "job"))
        self.assertNotIn("job_read", self.call(b, "job", {"job": second}))
        other = self.call(a, "job", {"job": second})
        fake = dict(other, job_read=dict(job=second, epoch=a.epoch + 1))
        self.c.acknowledge(a, turn, confirmed=[pending, fake, read, read, dict(other, request_id=read["request_id"])])
        event = self.c.claim(a)
        self.assertNotIn(first, event.text)
        self.assertIn(second, event.text)
        self.assertIn(third, event.text)
        self.assertIn("transfer_timeout", event.text)
        self.assertNotIn("pypi.org", event.text)
        with patch("smat.sources._get", return_value=b"{}"):
            last = self.result(a, "acquire", **req)["job"]
            self.wait(a, last)
        recovered = self.c.claim(a, recover=True)
        self.assertTrue(recovered.text.endswith(event.text))
        self.assertEqual(recovered.batch_id, event.batch_id)
        self.c.acknowledge(a, recovered, confirmed=[self.call(a, "job", {"job": last})])
        self.assertIsNone(self.c.claim(a))
        self.assertEqual(self.result(a, "job", job=first)["state"], "finished")
        self.end()

    def test_job_summary_bounds_order_and_safe_details(self):
        from smat import notices, peers
        from smat.db import transaction

        (a,) = self.start(Task.new(self.work, self.home))
        keys = [uuid4().hex for _ in range(19)]
        with transaction() as cur:
            for i, key in enumerate(keys):
                if i == 18:
                    peers.enqueue(cur, self.run, a.member, "dm", "between")
                notices.completed_job(cur, self.run, a.member, {"job_id": key}, "finished",
                                      {"exit_code": 2, "output": "private"})
        for group in (keys[:16], keys[16:18], [], keys[18:]):
            delivery = self.c.claim(a)
            self.assertEqual(delivery.kind, "job" if group else "dm")
            self.assertEqual([key for key in keys if key in delivery.text], group)
            if group:
                self.assertIn("nonzero_exit", delivery.text)
                self.assertNotIn("private", delivery.text)
            self.c.acknowledge(a, delivery)
        self.assertIsNone(self.c.claim(a))
        self.end()

    def test_private_denial_audit_only_normalized_hostname(self):
        from smat.db import transaction

        (a,) = self.start(Task.new(self.work, self.home, tooling=Tooling(acquire=True)))
        req = {"url": "https://Blocked.example.org/private", "metadata": True}
        key = uuid4().hex
        with patch("smat.sources._chunks") as transfer:
            reply = self.call(a, "acquire", req, key)
            self.assertEqual(reply, self.call(a, "acquire", req, key))
            self.assertEqual(reply["error"]["code"], "ORIGIN_DENIED")
            self.assertNotIn("blocked.example.org", str(reply).lower())
            self.assertNotIn("private", str(reply))
            transfer.assert_not_called()
        with transaction() as cur:
            cur.execute("SELECT hostname FROM denied_origins WHERE run_id=%s", (self.run,))
            self.assertEqual(list(cur.fetchall()), [{"hostname": "blocked.example.org"}])
        self.assertNotIn("blocked.example.org", str(self.end()).lower())

    def test_acquisition_reports_transport_reason_without_server_text(self):
        (peer,) = self.start(Task.new(self.work, self.home, tooling=Tooling(acquire=True)))
        with (
            patch("smat.sources.socket") as client,
            patch("smat.sources._curl", return_value=[b"HTTP/2 302 \r\nContent-Type: text/html\r\n\r\nprivate"]),
        ):
            client.gaierror = socket.gaierror
            client.getaddrinfo.return_value = [(0, 0, 0, 0, ("8.8.8.8", 443))]
            key = self.result(peer, "acquire", url="https://pypi.org/file", metadata=True)["job"]
            row = self.wait(peer, key)
        self.assertEqual(row["state"], "failed")
        self.assertIn("3xx", row["error"])
        self.assertNotIn("private", row["error"])
        self.end()

    def test_registry_integrity_stream_and_cache(self):
        (peer,) = self.start(Task.new(self.work, self.home, tooling=Tooling(acquire=True)))
        url = "https://registry.npmjs.org/example.tgz"
        data = b"test archive"
        pin = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
        sha = hashlib.sha256(data).hexdigest()
        for invalid in (pin[:-1], pin + " " + pin, pin.replace("512", "1"), pin[:-3] + "B=="):
            with self.assertRaises(ValueError):
                tooling.Acquire(url=url, integrity=invalid)
        with self.assertRaises(ValueError):
            tooling.Acquire(url=url, integrity=pin, sha256=sha)

        def get():
            return self.wait(peer, self.result(peer, "acquire", url=url, integrity=pin)["job"])

        store = tooling.store(self.task)
        with patch("smat.sources._chunks", return_value=[data, b"!"]):
            self.assertIn("SHA-512", get()["error"])
            self.assertFalse(list(store.path.iterdir()))
        with patch("smat.sources._chunks", return_value=[data[:1], data[1:]]) as transfer:
            first = get()
            self.assertEqual(first["sha256"], sha)
            self.assertEqual(get()["cached_from"], first["job_id"])
            self.assertEqual(self.result(peer, "inventory")["receipts"][0]["integrity"], pin)
            store.target(sha).write_bytes(b"wrong")
            self.assertIn("SHA-512", get()["error"])
            transfer.assert_called_once()
        self.end()

    def test_full_run_acquisition_reservations_include_cache_hits_and_failures(self):
        (peer,) = self.start(Task.new(self.work, self.home, tooling=Tooling(acquire=True)))
        req = dict(url="https://nodejs.org/file", max_bytes=host.INPUTS)
        pin = hashlib.sha256(b"ok").hexdigest()
        with patch("smat.sources._chunks", return_value=[b"ok"]) as fetch:
            for digest in ("0" * 64, pin, pin, pin):
                key = self.result(peer, "acquire", **req, sha256=digest)["job"]
                job = self.wait(peer, key)
                self.assertEqual(job["state"], "finished" if digest == pin else "failed")
                self.assertEqual(job["reserved_bytes"], host.INPUTS)
            self.assertEqual(fetch.call_count, 2)
            reply = self.call(peer, "acquire", dict(req, sha256=pin, max_bytes=1))
            self.assertEqual(reply["error"]["code"], "LIMIT")
        self.end()

    def test_controlled_download_without_execution(self):
        (peer,) = self.start(Task.new(self.work, self.home, tooling=Tooling(acquire=True)))
        for name in ("execute", "install", "inspect_metadata", "lookup"):
            self.assertEqual(self.call(peer, name)["error"]["code"], "DENIED")
        self.assertIn("acquire", self.task.tools)
        req = {"url": "https://pypi.org/pypi/sample/json", "metadata": True}
        data = b'{' + b' ' * 8192 + b'"version": "1.0"}'
        with patch("smat.sources._get", return_value=data) as fetch:
            for override, reason in (
                ({"url": "https://blocked.example.org/"}, "ORIGIN_DENIED"),
                ({"metadata": False}, "INVALID_REQUEST"),
                ({"url": "https://pypi.org/?secret"}, "INVALID_REQUEST"),
            ):
                reply = self.call(peer, "acquire", req | override)
                self.assertEqual(reply["error"]["code"], reason)
            fetch.assert_not_called()
            key = uuid4().hex
            request = self.call(peer, "acquire", req, key)
            self.assertEqual(request, self.call(peer, "acquire", req, key))
            item = self.wait(peer, request["result"]["job"])
            self.assertEqual(item["state"], "finished", item)
            self.assertEqual(item["seconds"], 15)
            self.assertEqual(item["reserved_bytes"], tooling.METADATA)
            fetch.assert_called_once()
            first = self.result(peer, "inventory", metadata=item["job_id"])
            last = self.result(peer, "inventory", metadata=item["job_id"], offset=first["next_offset"])
            self.assertEqual(first["untrusted_text"] + last["untrusted_text"], data.decode())
            with patch("smat.tooling.RUN_BYTES", tooling.METADATA + 12):
                bad = self.result(peer, "acquire", **req, max_bytes=12)
                self.assertEqual(self.wait(peer, bad["job"])["state"], "failed")
                self.assertEqual(self.call(peer, "acquire", req)["error"]["code"], "LIMIT")
        self.assertEqual(len(self.result(peer, "inventory")["receipts"]), 1)
        self.end()

    def test_metadata_inspection_is_disposable_and_run_scoped(self):
        image = self.broker()
        grants = Tooling(acquire=True)
        self.init()
        a, b = self.start(Task.new(self.work, self.home, runner=image, tooling=grants), 2)
        self.assertIn("inspect_metadata", self.task.tools)
        self.assertNotIn("install", self.task.tools)
        self.assertNotIn("lookup", self.task.tools)

        def acquire(data, metadata=True):
            with patch("smat.sources._chunks", return_value=[data]):
                key = self.result(
                    a, "acquire", url="https://pypi.org/pypi/sample/json",
                    metadata=metadata, sha256=hashlib.sha256(data).hexdigest(),
                )["job"]
                return self.wait(a, key)

        raw = b'{"noise":"' + b'x' * (host.INSPECTION // 32) + b'","number":41}'
        first = acquire(raw)
        second = acquire(b'{"number":1}')
        # Identical object hashes must not confer metadata selection rights.
        distribution = acquire(raw, metadata=False)
        self.assertEqual(first["sha256"], distribution["sha256"])
        files = {"a.json": first["job_id"], "b.json": second["job_id"]}
        command = """set -e
            test ! -e /tmp/task
            test ! -e /tmp/smat-tools
            test ! -e /smat-home
            test "$(id -u)" = 10001
            test "$(ls /sys/class/net)" = lo
            test "$PWD" = /tmp/inputs
            python -I -c 'import glob, json; print(sum(json.load(open(f))["number"] for f in glob.glob("*")))'
            echo changed > a.json
            mkdir /tmp/smat-tools && echo discard > /tmp/smat-tools/file
        """
        req = {"command": command, "files": files}
        objects = tooling.store(self.task)
        before = set(objects.path.iterdir())
        for override in (
            {"capture": True}, {"environment": first["job_id"]},
            {"files": {"../x": first["job_id"]}}, {"files": {}},
        ):
            reply = self.call(b, "inspect_metadata", req | override)
            self.assertEqual(reply["error"]["code"], "INVALID_REQUEST")
        excessive = {str(i): first["job_id"] for i in range(32)}
        reply = self.call(b, "inspect_metadata", req | {"files": excessive})
        self.assertEqual(reply["error"]["code"], "LIMIT")
        key = uuid4().hex
        with patch("smat.sources._chunks") as fetch:
            reply = self.call(b, "inspect_metadata", req, key)
            self.assertEqual(reply, self.call(b, "inspect_metadata", req, key))
            job = self.wait(a, reply["result"]["job"])
            fetch.assert_not_called()
        self.assertEqual(job.get("output"), "42\n", job)
        self.assertEqual(job["exit_code"], 0)
        self.assertFalse(job["truncated"])
        self.assertEqual(job["parameters"]["files"], files)
        self.assertEqual(job["parameters"]["digests"][first["job_id"]], first["sha256"])
        self.assertEqual(job["reserved_bytes"], 0)
        self.assertFalse(job["tree_id"])
        self.assertTrue({"sha256", "environment", "output_tree"}.isdisjoint(job))
        self.assertEqual(set(objects.path.iterdir()), before)
        self.assertEqual(objects.read(first["sha256"]), raw)
        self.assertEqual(len(self.result(b, "inventory")["receipts"]), 3)
        for bad in (distribution, job):
            mixed = files | {"b.json": bad["job_id"]}
            reply = self.call(b, "inspect_metadata", req | {"files": mixed})
            self.assertEqual(reply["error"]["code"], "NOT_FOUND")
        noisy = self.result(
            b, "inspect_metadata", files=files, command="cat a.json; exit 3"
        )
        failed = self.wait(b, noisy["job"])
        self.assertEqual(failed["exit_code"], 3)
        self.assertTrue(failed["truncated"])
        self.assertEqual(len(failed["output"]), host.INSPECT_LIMIT)
        objects.target(second["sha256"]).write_bytes(b"changed")
        with patch("smat.sources._chunks") as fetch:
            damaged = self.result(b, "inspect_metadata", **req)
            failure = self.wait(b, damaged["job"])
            self.assertEqual(failure["state"], "failed")
            self.assertIn("integrity", failure["error"])
            fetch.assert_not_called()
        record = self.end()
        (c,) = self.start(Task.reopen(
            self.work, self.home, record, continuing=True, runner=image, tooling=grants,
        ))
        reply = self.call(c, "inspect_metadata", req)
        self.assertEqual(reply["error"]["code"], "NOT_FOUND")
        self.end()

    def test_cancel_download_and_fence_late_result(self):
        task = Task.new(self.work, self.home, tooling=Tooling(acquire=True))
        a, b = self.start(task, 2)
        entered = threading.Event()
        release = threading.Event()
        done = threading.Event()
        data = b"x" * host.CHUNK
        req = {"url": "https://files.pythonhosted.org/x", "sha256": hashlib.sha256(data).hexdigest(),
               "max_bytes": len(data)}

        def delayed(*args, **kwargs):
            yield data[:32768]
            entered.set()
            release.wait(5)
            done.set()
            yield data[32768:]

        objects = tooling.store(task)
        with patch("smat.sources._chunks", side_effect=delayed):
            key = self.result(a, "acquire", **req)["job"]
            try:
                self.assertTrue(entered.wait(5))
                partial, = objects.path.iterdir()
                self.assertTrue(partial.name.startswith(".pending-"))
                self.assertEqual(partial.stat().st_size, 32768)
                cancel = {"job": key, "cancel": True}
                self.assertEqual(self.call(b, "job", cancel)["error"]["code"], "DENIED")
                self.assertEqual(self.result(a, "job", **cancel)["state"], "cancelled")
            finally:
                release.set()
            self.assertTrue(done.wait(5))
        with objects.locked():
            self.assertFalse(list(objects.path.iterdir()))
        self.assertEqual(self.result(b, "inventory")["receipts"], [])
        self.assertEqual(self.wait(b, key)["state"], "cancelled")
        self.end()

    def test_receipt_visibility_and_invalid_installations(self):
        image = self.broker()
        grants = Tooling(acquire=True, install=True, reuse=True)
        (peer,) = self.start(Task.new(self.work, self.home, runner=image, tooling=grants))
        req = {"url": "https://files.pythonhosted.org/a", "max_bytes": 2}

        def run(tool, **args):
            return self.wait(peer, self.result(peer, tool, **args)["job"])

        with patch("smat.sources._chunks", return_value=[b"{}"]):
            failed = run("acquire", **req, sha256="0" * 64)
            self.assertEqual(failed["state"], "failed")
            self.assertIn("SHA-256 mismatch", failed["error"])
            good = run("acquire", **req, sha256=hashlib.sha256(b"{}").hexdigest())
            files = {"input": good["job_id"]}
            prefix = "mkdir /tmp/smat-tools && cd /tmp/smat-tools && "
            for command in (f"truncate -s {encoding.MAX_BYTES + 1} large", "ln -s /etc/passwd link"):
                result = run("install", files=files, command=prefix + command)
                self.assertEqual(result["state"], "failed", result)
                self.assertNotIn("sha256", result)
            install = run("install", files=files, command=prefix + "echo ok > test")
            self.assertEqual(install["state"], "finished", install)
            for _ in range(17):
                meta = run("acquire", **req, metadata=True)
            first = self.result(peer, "inventory")
            self.assertEqual(first["next_offset"], 16)
            second = self.result(peer, "inventory", offset=first["next_offset"])
            self.assertEqual(len(second["receipts"]), 3)
            self.assertIsNone(second["next_offset"])
            for job in (failed, meta, install):
                reply = self.call(peer, "install", {
                    "files": {"data": job["job_id"]}, "command": "true"
                })
                self.assertEqual(reply["error"]["code"], "NOT_FOUND")
        record = self.end()
        (peer,) = self.start(Task.reopen(
            self.work, self.home, record, continuing=True, runner=image,
            tooling=Tooling(install=True, reuse=True),
        ))
        items = self.result(peer, "inventory")["receipts"]
        self.assertEqual([r["job_id"] for r in items], [install["job_id"], good["job_id"]])
        self.assertEqual(self.call(peer, "inventory", {"metadata": meta["job_id"]})["error"]["code"], "NOT_FOUND")
        key = self.result(peer, "install", files=files, command=prefix + "touch tmp; sleep 20")["job"]
        time.sleep(0.5)
        self.c.interrupt(self.run)
        job = self.c.export(self.run)["task"]["workbench"]["jobs"][0]
        self.assertEqual((job["job_id"], job["state"]), (key, "interrupted"))
        self.assertNotIn("environment", job)
        self.end()

    def test_two_peer_install_recovery_and_reuse(self):
        image = self.broker()
        grants = Tooling(acquire=True, install=True, reuse=True)
        self.init()
        a, b = self.start(Task.new(self.work, self.home, runner=image, tooling=grants), 2)
        self.assertNotIn("lookup", self.task.tools)
        reader, number, other = (
            sample("sample_reader", "1.0", "from sample_number import parse\n", "sample-number>=1,<2"),
            sample("sample_number", "1.0", "parse = int\n"),
            sample("sample_number", "2.0", "def parse(s): return -1\n"),
        )
        files = dict([reader, number, other])

        def download(url, *args, **kwargs):
            return [files[url.rsplit("/", 1)[1]]]

        def acquire(peer, name):
            return self.result(peer, "acquire", url="https://files.pythonhosted.org/" + name,
                               sha256=hashlib.sha256(files[name]).hexdigest(), max_bytes=len(files[name]))["job"]

        def run(peer, tool, **kwargs):
            return self.wait(peer, self.result(peer, tool, **kwargs)["job"])

        with patch("smat.sources._chunks", side_effect=download) as fetch:
            with ThreadPoolExecutor(2) as pool:
                keys = list(pool.map(lambda peer: acquire(peer, reader[0]), (a, b)))
            results = [self.wait(a, key) for key in keys]
            self.assertEqual([j["state"] for j in results], ["finished"] * 2, results)
            self.assertEqual(sum(j["stored"] for j in results), 1)
            self.assertIn(next(j["cached_from"] for j in results if not j["stored"]), keys)
            fetch.assert_called_once()
            refs = {reader[0]: keys[0], other[0]: acquire(b, other[0])}
            self.wait(a, refs[other[0]])
            install = """set -e
                test ! -e /tmp/task && test ! -w /usr && test ! -e /smat-home
                test "$(id -u)" = 10001
                test "$(ls /sys/class/net)" = lo
                python -I -m pip --isolated install --no-index --find-links=. --only-binary=:all: --no-cache-dir --no-compile --target /tmp/smat-tools sample-reader
            """
            failed = run(a, "install", files=refs, command=install)
            self.assertEqual(failed["state"], "failed", failed)
            self.assertIn("No matching distribution", failed["output"])
            self.assertIn("pids", failed)
            self.assertNotIn("environment", failed)
            refs[number[0]] = acquire(a, number[0])
            self.wait(b, refs[number[0]])
            installed = run(b, "install", files=refs, command=install)
            self.assertEqual(installed["state"], "finished", installed)
            self.assertIn("pids", installed)
            env = installed["environment"]
            self.assertEqual(installed["platform"]["system"], "Linux")
            self.assertEqual(installed["parameters"]["files"], refs)
            self.assertEqual(fetch.call_count, 3)
        saved = self.c.export(self.run)
        self.assertFalse(any(j["matches_integration"] for j in saved["task"]["workbench"]["jobs"]))
        self.c.task = Task.reopen(self.work, self.home, saved)
        self.assertEqual(self.c.task.tooling, grants)
        objects = tooling.store(self.task)
        for digest in installed["parameters"]["digests"].values():
            objects.remove(digest)
        command = """set -e
            test ! -e /tmp/inputs
            test ! -e /tmp/smat-tools/previous
            python -c 'from sample_reader import parse; print(parse("42"))'
            touch /tmp/smat-tools/previous
            rm /tmp/smat-tools/sample_number.py
        """
        args = {"command": command, "environment": env, "space": "integration"}
        with patch("smat.sources._chunks") as fetch:
            first = run(a, "execute", **args, capture=True)
            self.assertEqual(first.get("output"), "42\n", first)
            self.assertIn("pids", first)
            self.assertEqual(first["output_tree"], first["tree_id"])
            self.assertEqual(first["parameters"]["digests"][env], installed["sha256"])
            self.assertEqual(git(self.work, "show", ":a"), "staged")
            self.assertEqual((self.work / "a").read_text(), "dirty")
            record = self.end()
            (c,) = self.start(Task.reopen(self.work, self.home, record, continuing=True,
                                          runner=image, tooling=Tooling(reuse=True)))
            for tool in ("install", "acquire", "inspect_metadata", "lookup"):
                self.assertEqual(self.call(c, tool)["error"]["code"], "DENIED")
            self.assertEqual([r["job_id"] for r in self.result(c, "inventory")["receipts"]], [env])
            second = run(c, "execute", **args)
            self.assertEqual(second.get("output"), "42\n", second)
            self.assertEqual(second["exit_code"], 0)
            self.assertEqual(second["tree_id"], first["tree_id"])
            objects.target(installed["sha256"]).write_bytes(b"changed")
            self.assertIn("integrity", run(c, "execute", **args)["error"])
            objects.remove(installed["sha256"])
            self.assertIn("missing", run(c, "execute", **args)["error"])
            self.assertFalse(list(objects.path.iterdir()))
            record = self.end()
            (c,) = self.start(Task.reopen(self.work, self.home, record, continuing=True, runner=image))
            self.assertNotIn("inventory", self.task.tools)
            self.assertEqual(self.call(c, "execute", args)["error"]["code"], "DENIED")
            record = self.end()
            (c,) = self.start(Task.reopen(self.work, self.home, record, continuing=True,
                                          runner="sha256:" + "0"*64, tooling=Tooling(reuse=True)))
            self.assertEqual(self.call(c, "execute", args)["error"]["code"], "NOT_FOUND")
            self.end()
            (c,) = self.start(Task.new(self.work, self.home, runner=image, tooling=grants))
            self.assertEqual(self.call(c, "execute", args)["error"]["code"], "NOT_FOUND")
            self.assertEqual(self.call(c, "install", {"files": refs, "command": install})["error"]["code"], "NOT_FOUND")
            self.end()
            fetch.assert_not_called()

    def test_pid_burst_and_denials_survive_job_export(self):
        image = self.broker()
        (peer,) = self.start(Task.new(self.work, self.home, runner=image))
        # Threads have exited by the time the broker reads the counters.
        command = """python - <<'PY'
import threading
release = threading.Event()
threads = []
try:
    for _ in range(300):
        thread = threading.Thread(target=release.wait)
        thread.start()
        threads.append(thread)
finally:
    release.set()
    for thread in threads:
        thread.join()
PY"""
        def burst():
            return self.wait(peer, self.result(peer, "execute", command=command)["job"])

        passed = burst()
        self.assertEqual(passed.get("exit_code"), 0, passed)
        self.assertEqual(passed["command_network"], "offline")
        self.assertEqual(passed["command_profile"], "offline")
        usage = passed["pids"]
        if usage["limit"] is None:
            self.skipTest("PID counters require a private cgroup v2 with pids enabled")
        self.assertEqual(usage["limit"], 4096)
        if usage["peak"] is not None:
            self.assertGreaterEqual(usage["peak"], 301)
        self.assertEqual(usage["denied"], 0)
        # Cap just this test container; don't try to exhaust the normal allowance.
        with patch.object(host, "JOB_PIDS", 64):
            failed = burst()
        self.assertNotEqual(failed["exit_code"], 0)
        self.assertEqual(failed["pids"]["limit"], 64)
        self.assertGreater(failed["pids"]["denied"], 0)
        if usage["peak"] is not None:
            self.assertEqual(failed["pids"]["peak"], 64)
        exported = self.c.export(self.run)["task"]["workbench"]["jobs"]
        self.assertEqual([j["pids"] for j in exported], [failed["pids"], usage])
        self.end()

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
import base64
import hashlib
import io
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
        expired = self.wait(
            a, self.result(a, "execute", command="sleep 20", seconds=1)["job"]
        )
        self.assertEqual(expired["state"], "timeout")
        self.assertIn("pids", expired)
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
