import unittest

from smat.handoff import ContextUnavailable, Entry, kickoff


class HandoffTests(unittest.TestCase):
    def test_copy_keeps_approved_order_and_drops_private_data(self):
        history = (
            Entry("user", "first", True),
            Entry("assistant", "private"),
            Entry("tool", "second", True),
        )
        result = kickoff("hello", "copy", history=history, max_bytes=512)
        self.assertNotIn("private", result)
        self.assertLess(result.index("first"), result.index("second"))
        self.assertIn('"role": "tool"', result)

    def test_fresh_discards_even_shareable_entries(self):
        text = kickoff(
            "hello", "fresh", history=(Entry("user", "private", True),), max_bytes=512
        )
        self.assertNotIn("private", text)
        self.assertNotIn('"history"', text)

    def test_refuse_unsupported_or_oversized_copy(self):
        with self.assertRaises(ContextUnavailable):
            kickoff("hello", "copy", max_bytes=512)
        with self.assertRaises(ContextUnavailable):
            kickoff(
                "hello", "copy", history=(Entry("system", "bad", True),), max_bytes=512
            )
        result = kickoff("🐈", "copy", history=(), max_bytes=512)
        with self.assertRaises(ContextUnavailable):
            kickoff("🐈", "copy", history=(), max_bytes=len(result))

    def test_invalid_handoff_or_mode(self):
        with self.assertRaises(ValueError):
            kickoff("  ", "fresh", max_bytes=512)
        with self.assertRaises(ValueError):
            kickoff("work", "implicit", max_bytes=512)
