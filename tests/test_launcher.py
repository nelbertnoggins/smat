"""Host/skill contracts without Docker, host sign-ins or provider traffic."""

import os
import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from smat import service, skill
from smat.direct import LOGIN, Profile
from smat.tools import PROCESS_TOOLS

PROFILE = Profile("sha256:" + "f" * 64, LOGIN, "gpt-6-luna", "0.5x")
BRIEF = {
    "goal": "--access=edit",
    "scope": "notes",
    "constraints": "offline",
    "approval": "never",
}


class Launcher(unittest.TestCase):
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
            skill.arguments(PROFILE) as args,
        ):
            self.assertNotIn("PRIVATE", str(args))
            self.assertNotIn("shell", str(args))
            self.assertFalse(set(skill.CONTRACTS) & {t["name"] for t in PROCESS_TOOLS})

    def test_no_chat_or_authority_injection(self):
        def submit(**kw):
            return skill.command({"name": "submit", "arguments": BRIEF | kw}, PROFILE)

        cmd = submit()
        self.assertIn("--goal=--access=edit", cmd)
        self.assertIn("--access=review", cmd)
        self.assertNotIn("--access=edit", cmd)
        for extra in (
            {"history": "chat"},
            {"approval": "manual"},
            {"provider": "other"},
            {"scope": "  "},
            {"access": "edit"},
            {"previous_run": "--allow-output"},
        ):
            with self.assertRaises(ValueError):
                submit(**extra)
        with self.assertRaises(KeyError):
            skill.command({"name": "approve", "arguments": {}}, PROFILE)

    def test_duplicate_start_not_dispatched(self):
        run = "a" * 32
        self.assertFalse(
            service.dispatch({"action": "start", "run": run}, {run: object()})
        )
        with self.assertRaises(ValueError):
            service.dispatch({"action": "start", "run": "../bad"}, {})
