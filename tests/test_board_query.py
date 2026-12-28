import unittest

from smat.board_query import compile_filter


class BoardQueryTests(unittest.TestCase):
    def test_run_and_visibility_always_precede_grouped_filters(self):
        sql, params = compile_filter(
            "run", query="alpha|beta&gamma", types=["FAIL", "FACT"]
        )
        like = "content LIKE %s ESCAPE '\\\\'"
        self.assertEqual(
            sql,
            f"run_id = %s AND state = 'visible' AND ({like} OR ({like} AND {like})) AND type IN (%s, %s)",
        )
        self.assertEqual(
            params, ("run", "%alpha%", "%beta%", "%gamma%", "FAIL", "FACT")
        )

    def test_like_wildcards_and_escaped_operators_are_literal(self):
        sql, params = compile_filter("run", query=r"30%_off\&more", note_id="note")
        self.assertEqual(params, ("run", "note", r"%30\%\_off&more%"))
        self.assertNotIn("off", sql)

    def test_type_only_and_id_only(self):
        self.assertEqual(compile_filter("r", types=["CLAIM"])[1], ("r", "CLAIM"))
        self.assertEqual(compile_filter("r", note_id="n")[1], ("r", "n"))

    def test_reject_invalid_or_unbounded_filters(self):
        for filters in (
            {},
            {"types": ["RETIRE"]},
            {"query": "a|"},
            {"query": "a" * 2049},
            {"query": "|".join(["a"] * 33)},
            {"query": "(" * 33 + "a" + ")" * 33},
        ):
            with self.subTest(filters=filters), self.assertRaises(ValueError):
                compile_filter("r", **filters)
