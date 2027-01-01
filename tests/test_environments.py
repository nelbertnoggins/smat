"""Stage 11.4 local controls. Never download a package or run its code here."""

import hashlib
import io
import os
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from probes.harness.environment_test import fixture
from smat import tooling
from smat.runner import host, prefix
from smat.runner.objects import Installation, Store


def digest(data):
    return hashlib.sha256(data).hexdigest()


class InputCounts(unittest.TestCase):
    def test_schema_and_broker_enforce_independent_limits(self):
        for operation, model, limit in (
            ("install", tooling.Install, 128),
            ("inspect_metadata", tooling.InspectMetadata, 32),
        ):
            schema = model.model_json_schema()["properties"]["files"]
            self.assertEqual(schema["maxProperties"], limit)
            for count in (0, limit, limit + 1):
                files = {f"input-{i}": f"{i:032x}" for i in range(count)}
                job = dict(command="true", seconds=1, cwd="", capture=[])
                job[operation] = [[name, 1] for name in files]
                with self.subTest(operation=operation, count=count), patch.object(
                    host, "disposable", side_effect=AssertionError("start runner")
                ) as start:
                    if count == limit:
                        model(files=files, command="true")
                        with self.assertRaisesRegex(AssertionError, "start runner"):
                            host.execute(None, "image", job, size=count, sink=io.BytesIO())
                        start.assert_called_once()
                    else:
                        with self.assertRaises(ValueError):
                            model(files=files, command="true")
                        with self.assertRaises(ValueError):
                            host.execute(None, "image", job, size=count, sink=io.BytesIO())
                        start.assert_not_called()


class Objects(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.store = self.open()

    def open(self, task="a" * 32):
        return Store(self.root, task, object_limit=6, task_limit=10)

    def test_concurrent_identical_requests_open_one_source(self):
        barrier = threading.Barrier(2)
        reads = []
        key = digest(b"abcdef")

        def fetch():
            reads.append(1)
            yield b"abc"
            yield b"def"

        def request(_):
            store = self.open()
            barrier.wait(timeout=5)
            return store.put(key, fetch())

        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(request, range(2)), [True, False])
        self.assertEqual(reads, [1])
        self.assertEqual(self.open().read(key), b"abcdef")
        self.assertEqual(self.store.target(key).stat().st_mode & 0o777, 0o600)

    def test_concurrent_different_objects_cannot_overbook(self):
        def request(body):
            try:
                return self.open().put(digest(body), [body])
            except ValueError as exc:
                self.assertIn("limit", str(exc))
                return False

        with ThreadPoolExecutor(2) as pool:
            results = pool.map(request, [b"first", b"second"])
            self.assertCountEqual(results, [True, False])
        self.assertEqual(len(list(self.store.path.iterdir())), 1)

    def test_miss_corruption_and_explicit_removal(self):
        one, two = digest(b"one"), digest(b"two")
        self.store.put(one, [b"one"])
        self.store.put(two, [b"two"])
        with self.assertRaises(FileNotFoundError):
            self.open("b" * 32).read(one)
        self.store.target(one).write_bytes(b"bad")
        with self.assertRaisesRegex(ValueError, "integrity"):
            self.store.read(one)
        with self.assertRaisesRegex(ValueError, "integrity"):
            self.store.put(one, [b"one"])
        self.store.remove(one)
        self.store.remove(one)
        with self.assertRaises(FileNotFoundError):
            self.store.read(one)
        self.assertEqual(self.open().read(two), b"two")

    def test_interruption_limits_and_stale_staging(self):
        def interrupted():
            yield b"half"
            raise TimeoutError

        key = digest(b"whole")
        with self.assertRaises(TimeoutError):
            self.store.put(key, interrupted())
        for chunks in ([b"sixsix", b"!"], [b"wrong"], []):
            with self.assertRaises(ValueError):
                self.store.put(key, chunks)
        self.assertFalse(list(self.store.path.iterdir()))
        orphan = self.store.path / ".pending-crashed"
        orphan.write_bytes(b"half")
        self.assertTrue(self.open().put(key, [b"whole"]))
        self.assertFalse(orphan.exists())
        self.assertEqual(self.store.read(key), b"whole")

    def test_receipt_bound_to_task_and_runner_even_with_identical_bytes(self):
        other = self.open("b" * 32)
        key = digest(b"data")
        for store in (self.store, other):
            store.put(key, [b"data"])
        receipt = Installation(self.store.task, "original", ("setup",), (), key)
        with self.assertRaises(ValueError):
            receipt.load(other, "original")
        with self.assertRaises(ValueError):
            receipt.load(self.store, "replacement")
        self.assertEqual(receipt.load(self.open(), "original"), b"data")

    def test_verified_input_pinned_until_transfer_closes(self):
        key = digest(b"sample")
        self.store.put(key, [b"sample"])
        with self.store.verified(key) as (source, size):
            self.store.remove(key)
            self.assertEqual(source.read(size), b"sample")
        self.assertTrue(source.closed)
        self.assertFalse(self.store.target(key).exists())

    def test_reject_paths_and_symlinks(self):
        for invalid in ("../", "", "1" * 64, "../" + "a" * 29):
            with self.assertRaises(ValueError):
                self.open(invalid)
        for invalid in ("../", "", "../" + "a" * 61, "1" * 32):
            with self.assertRaises(ValueError):
                self.store.read(invalid)
        key = digest(b"one")
        outside = self.root / "outside"
        outside.write_bytes(b"one")
        self.store.target(key).symlink_to(outside)
        with self.assertRaises(OSError):
            self.store.read(key)


class Prefix(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = self.root / "src"
        self.source.mkdir()
        self.target = self.root / "dst"

    def freeze(self):
        stream = io.BytesIO()
        prefix.freeze(self.source, stream)
        return stream.getvalue()

    def test_fixture_matches_independent_pin(self):
        self.assertEqual(
            digest(fixture()),
            "a3f2a94a2f8d4087857c229b8b286a238e6782e6eb3a97d36b4efb6ae9023b51",
        )

    def test_repeatable_round_trip_and_safe_modes(self):
        (self.source / "bin").mkdir()
        tool = self.source / "bin" / "tool"
        tool.write_bytes(b"a\0b")
        tool.chmod(0o4755)
        (self.source / "empty").touch()
        data = self.freeze()
        self.assertEqual(self.freeze(), data)
        prefix.restore(self.target, io.BytesIO(data))
        restored = self.target / "bin" / "tool"
        self.assertEqual(restored.read_bytes(), b"a\0b")
        self.assertEqual(restored.stat().st_mode & 0o7777, 0o700)
        self.assertEqual((self.target / "empty").stat().st_mode & 0o777, 0o600)
        with self.assertRaises(FileExistsError):
            prefix.restore(self.target, io.BytesIO(data))

    def test_special_files_empty_and_oversized_install(self):
        bad = self.source / "bad"
        with self.assertRaises(ValueError):
            self.freeze()
        (self.root / "hardlink").touch()
        for create in (
            lambda: bad.symlink_to(self.root),
            lambda: bad.symlink_to(self.root / "missing"),
            lambda: os.mkfifo(bad),
            lambda: bad.hardlink_to(self.root / "hardlink"),
        ):
            create()
            with self.assertRaises((ValueError, OSError)):
                self.freeze()
            bad.unlink()
        bad.write_bytes(b"abc")
        with patch.object(prefix, "MAX_BYTES", 2), self.assertRaises(ValueError):
            self.freeze()
        data = self.freeze()
        with patch.object(prefix, "MAX_FILES", 0), self.assertRaises(ValueError):
            prefix.restore(self.target, io.BytesIO(data))

    def test_malformed_prefixes(self):
        end = prefix.HEADER.pack(0, 0, 0)

        def entry(name):
            return prefix.HEADER.pack(len(name), 0, 1) + name + b"X"

        tails = (
            end,
            entry(b"../outside") + end,
            entry(b"/absolute") + end,
            entry(b"a//b") + end,
            entry(b"a") * 2 + end,
            entry(b"a") + end + b"junk",
            entry(b"a"),
            entry(b"a")[:-1],
            prefix.HEADER.pack(1, 2, 0) + b"a" + end,
            prefix.HEADER.pack(1, 0, prefix.MAX_BYTES + 1) + b"a",
        )
        for idx, tail in enumerate(tails):
            with self.subTest(idx=idx), self.assertRaises((ValueError, OSError)):
                prefix.restore(self.root / str(idx), io.BytesIO(prefix.MAGIC + tail))
        self.assertFalse((self.root / "outside").exists())
