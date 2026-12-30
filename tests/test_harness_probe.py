"""Local checks for the Stage 7 probe. No Docker, accounts or network required."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from probes.harness import access
from probes.harness.fixture import TOOLS, Channel, profile
from probes.harness.peer import Peer
from probes.harness.probe import mounts, options


class HarnessProbe(unittest.TestCase):
    def test_scripted_route_is_closed(self):
        route = profile("loopback", 12345)
        self.assertEqual(
            route["COPILOT_PROVIDER_BASE_URL"], "http://127.0.0.1:12345/v1"
        )
        self.assertEqual(route["COPILOT_OFFLINE"], "true")
        with self.assertRaises(ValueError):
            profile("subscription", 12345)
        self.assertIn("--network=none", options("a", "b"))

    def test_bind_directories_are_disposable_and_separate_from_signins(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for sub in ("smat-home", "work"):
                (base / sub).mkdir()
                (base / sub / "keep").touch()
            with mounts(base, Path("/daemon")) as sources:
                for sub, source in zip(("smat-home", "work"), sources, strict=True):
                    self.assertTrue(
                        source.startswith(f"type=bind,src=/daemon/{sub}/stage7-")
                    )
                    self.assertTrue((base / sub / Path(source).name).is_dir())
            for sub in ("smat-home", "work"):
                self.assertEqual(list((base / sub).iterdir()), [base / sub / "keep"])

    def test_never_prompt_or_show_account_data(self):
        with (
            patch.object(access, "environment", return_value={"HOME": "/smat-home"}),
            patch.object(os, "umask"),
            patch("subprocess.call", return_value=0) as call,
            patch("builtins.print"),
        ):
            access.access("check")
            access.access("issue")
        self.assertEqual(len(call.call_args_list), 3)
        for action in call.call_args_list:
            self.assertIs(action.kwargs["stdout"], access.subprocess.DEVNULL)
            self.assertIs(action.kwargs["stderr"], access.subprocess.DEVNULL)
        first, second, third = [c.args[0] for c in call.call_args_list]
        self.assertEqual(
            first[:5], ["copilot", "--no-auto-update", "sessions", "list", "--remote"]
        )
        self.assertEqual(second[:3], ["gh", "auth", "status"])
        self.assertEqual(third[:3], ["gh", "issue", "view"])
        self.assertIn("GH_CONFIG_DIR", call.call_args_list[0].kwargs["env"])

    def test_access_probe_refuses_overrides_before_launch(self):
        with (
            patch.object(os, "getuid", return_value=10001),
            patch.dict(
                os.environ,
                {"HOME": "/smat-home", "COPILOT_OFFLINE": "true"},
                clear=True,
            ),
            self.assertRaisesRegex(SystemExit, "overrides"),
        ):
            access.environment()

    def test_wrong_or_unfinished_wait_is_not_a_checkpoint(self):
        client = Peer(None, "A")
        wait = {"wait_id": "a" * 32, "due_at": 123}
        client.updates = [
            {
                "toolCallId": "call_wait",
                "status": "completed",
                "rawOutput": {"content": json.dumps({"result": wait})},
            }
        ]
        client.receipt(wait)
        with self.assertRaises(RuntimeError):
            client.receipt(wait | {"wait_id": "b" * 32})
        client.updates[0]["status"] = "failed"
        with self.assertRaises(RuntimeError):
            client.receipt(wait)

    def test_private_context_and_subagent_tools_are_rejected(self):
        with patch.object(Channel, "__init__", return_value=None):
            channel = Channel("A")
        channel.member = "A"
        channel.secret = "probe-secret"
        channel.requests = []
        data = {
            "model": "gpt-4.1",
            "max_tokens": 512,
            "messages": [{"role": "user", "content": "PRIVATE_B"}],
            "tools": [{"function": {"name": "smat-" + t}} for t in TOOLS],
        }
        with self.assertRaisesRegex(RuntimeError, "Private context"):
            channel.complete(data)
        data["tools"].append({"function": {"name": "task"}})
        with self.assertRaisesRegex(RuntimeError, "Unexpected tools"):
            channel.complete(data)
