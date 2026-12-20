"""Offline checks for the combined benchmark. No API, model or private files required."""
import unittest
from unittest.mock import Mock

from scripts import evaluate_combined as bench


class CombinedEvaluationTests(unittest.TestCase):
    def test_questions_and_rubrics(self):
        rows = bench.questions()
        self.assertEqual(len({q["question"] for q in rows.values()}), len(rows))
        for category in ("ml", "dl", "code"):
            group = [q for q in rows.values() if q["category"] == category]
            self.assertGreaterEqual(len(group), 10)
            for q in group:
                self.assertTrue(q["answers"])
                self.assertTrue(q["key_points"])
                for label in q["answers"]:
                    first, last = label["pages"]
                    self.assertGreaterEqual(first, 1)
                    self.assertGreaterEqual(last, first)
        self.assertTrue(rows["p24"]["key_points"])
        self.assertEqual(rows["h16"]["key_points"], [])
        self.assertNotIn("key_points", rows["g01"])

    def test_citations_skip_python_and_inline_indexing(self):
        q = {"answers": [{"book": "B", "pages": [3, 3]}],
             "sources": [{"book": "A", "first_page": "3", "last_page": "4"},
                         {"book": "B", "first_page": "2", "last_page": "3"}]}
        answer = "See [1] and [9]. `x[2]`\n```python\ny = x[7]\n```"
        self.assertEqual(bench.citation_check(q, answer), (False, [9]))
        self.assertEqual(bench.citation_check(q, answer + "\n[2]"), (True, [9]))

    def test_syntax_check_never_runs_model_code(self):
        self.assertTrue(bench.compiles("```python\nraise RuntimeError()\n```"))
        self.assertFalse(bench.compiles("```python\nif :\n```"))
        self.assertFalse(bench.compiles("No example given."))

    def test_judge_count_mismatch_fails(self):
        client = Mock()
        result = client.messages.parse.return_value
        result.parsed_output.model_dump.return_value = {"key_points": [], "details": []}
        q = dict(id="test", question="Question", document="Evidence", answer="Answer",
                 key_points=["expected point"], details=[])
        with self.assertRaisesRegex(ValueError, "incorrect number"):
            bench.grade(q, client)
