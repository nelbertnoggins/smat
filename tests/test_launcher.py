"""Host/skill contracts without Docker, host sign-ins or provider traffic."""

import argparse
import os
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from smat import service, skill
from smat.defaults import Defaults
from smat.direct import LOGIN
from smat.tools import PROCESS_TOOLS

SETTINGS = Defaults(provider=LOGIN, model="gpt-6.1-sol")
BRIEF = {"goal": "--access=edit"}


class Launcher(unittest.TestCase):
    def test_defaults_overrides_and_strict_parsing(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "config.toml"
            with patch("smat.defaults.CONFIG", path):
                defaults = Defaults.load()
                self.assertEqual(
                    (defaults.access, defaults.approval), ("review", "never")
                )
                self.assertGreater(defaults.concurrent, 1)
                with self.assertRaisesRegex(ValueError, "provider"):
                    defaults.resolve(argparse.Namespace(command="start"))
                path.write_text(
                    'provider="copilot-login"\nmodel="gpt-6.1-sol"\naccess="edit"\nseconds=300'
                )
                live = Defaults.load()
                for cmd in ("start", "chat", "continue"):
                    settings = live.resolve(
                        argparse.Namespace(command=cmd, access="review", seconds=None)
                    )
                    self.assertEqual(
                        settings, SETTINGS.model_copy(update={"seconds": 300})
                    )
                offline = live.resolve(
                    argparse.Namespace(command="start", provider="scripted")
                )
                self.assertIsNone(offline.model)
                self.assertEqual(offline.access, "edit")
                for invalid in (
                    "bad toml",
                    'access="write"',
                    "allow_output=true",
                    "seconds=true",
                    "initial=4",
                    'model="--edit"',
                    "concurrent=0",
                    "seconds=3601",
                ):
                    path.write_text(invalid)
                    with self.assertRaisesRegex(ValueError, "config.toml"):
                        Defaults.load()

    def test_effort_defaults_override_and_scripted_isolation(self):
        settings = Defaults(provider=LOGIN, model="gpt-6.2-sol", effort="high")
        for command in ("chat", "start", "continue"):
            self.assertEqual(
                settings.resolve(argparse.Namespace(command=command)).effort, "high"
            )
            self.assertEqual(
                settings.resolve(
                    argparse.Namespace(command=command, effort="low")
                ).effort,
                "low",
            )
        self.assertIn(
            "--effort=high",
            skill.command({"name": "submit", "arguments": BRIEF}, settings),
        )
        offline = settings.resolve(
            argparse.Namespace(command="start", provider="scripted")
        )
        self.assertIsNone(offline.effort)
        self.assertIsNone(offline.model)
        with self.assertRaises(ValueError):
            Defaults(provider="scripted", effort="high")
        with self.assertRaises(ValueError):
            Defaults(provider=LOGIN, effort="invalid")

    def test_service_pins_model_and_effort_for_recovery(self):
        run = "a" * 32
        with (
            patch.dict(os.environ, SMAT_IMAGE_ID="sha256:" + "a" * 64),
            patch("smat.service.subprocess.Popen") as start,
        ):
            self.assertTrue(
                service.dispatch(
                    dict(
                        action="start",
                        run=run,
                        provider=LOGIN,
                        model="gpt-6.2-sol",
                        effort="high",
                    ),
                    {},
                )
            )
            self.assertEqual(
                start.call_args.args[0][-4:],
                ["--model", "gpt-6.2-sol", "--effort", "high"],
            )

    def test_application_resources_are_independent(self):
        launcher = runpy.run_path(str(Path(__file__).resolve().parents[1] / "bin/smat"))
        resources = launcher["resources"]
        defaults = ["--cpus=2", "--memory=2g", "--pids-limit=256"]
        with patch.dict(os.environ, clear=True):
            self.assertEqual(resources(), defaults)
            for i, (key, value, expected) in enumerate(
                [
                    ("SMAT_APP_CPUS", "4", "--cpus=4"),
                    ("SMAT_APP_MEMORY_GIB", "4", "--memory=4g"),
                    ("SMAT_APP_PIDS", "512", "--pids-limit=512"),
                ]
            ):
                os.environ[key] = value
                self.assertEqual(
                    resources(), defaults[:i] + [expected] + defaults[i + 1 :]
                )
                for invalid in (
                    "",
                    "0",
                    "-1",
                    "4g",
                    "1.5",
                    " 4",
                    "9999999",
                    "--privileged",
                ):
                    os.environ[key] = invalid
                    with self.assertRaisesRegex(SystemExit, key):
                        resources()
                del os.environ[key]

    def test_host_mounts(self):
        mounts = runpy.run_path(str(Path(__file__).resolve().parents[1] / "bin/smat"))[
            "mounts"
        ]
        with (
            tempfile.TemporaryDirectory() as root,
            patch.dict(
                os.environ,
                {"SMAT_HOME": root + "/home", "SMAT_WORK": root + "/work"},
                clear=True,
            ),
        ):
            Path(root, "work").mkdir()
            options = mounts()
            self.assertIn("dst=/work,bind-recursive=disabled,readonly", options[-1])
            self.assertIn("--read-only", options)
            self.assertNotIn("docker.sock", str(options))
            for bad in (root, root + "/work", str(Path.home())):
                os.environ["SMAT_HOME"] = bad
                with self.assertRaises(SystemExit):
                    mounts()

    def test_private_configuration(self):
        with (
            patch.dict(
                os.environ, SMAT_DB_PASSWORD="PRIVATE_DB", GH_TOKEN="PRIVATE_GH"
            ),
            skill.arguments(SETTINGS) as args,
        ):
            self.assertNotIn("PRIVATE", str(args))
            self.assertNotIn("shell", str(args))
            self.assertFalse(set(skill.CONTRACTS) & {t["name"] for t in PROCESS_TOOLS})

    def test_no_chat_or_authority_injection(self):
        def submit(**kw):
            return skill.command({"name": "submit", "arguments": BRIEF | kw}, SETTINGS)

        cmd = submit()
        self.assertIn("--goal=--access=edit", cmd)
        self.assertIn("--access=review", cmd)
        self.assertNotIn("--access=edit", cmd)
        for extra in (
            {"history": "chat"},
            {"approval": "manual"},
            {"provider": "other"},
            {"scope": "notes"},
            {"constraints": "offline"},
            {"goal": "  "},
            {"access": "edit"},
            {"previous_run": "--allow-output"},
        ):
            with self.assertRaises(ValueError):
                submit(**extra)
        with self.assertRaises(KeyError):
            skill.command({"name": "approve", "arguments": {}}, SETTINGS)

    def test_duplicate_start_not_dispatched(self):
        run = "a" * 32
        self.assertFalse(
            service.dispatch({"action": "start", "run": run}, {run: object()})
        )
        with self.assertRaises(ValueError):
            service.dispatch({"action": "start", "run": "../bad"}, {})
