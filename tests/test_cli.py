import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

from hooklab.bank import Bank
from hooklab.cli import main


def sample(hook_text, hook_type="question", language="ar", dialect="egyptian"):
    return {
        "schema": 1,
        "created_at": "2026-12-26T01:00:00Z",
        "language": language,
        "source": {"url": "https://example.com/reel/1", "platform": "instagram"},
        "hook": {
            "text": hook_text, "type": hook_type, "type_ar": "سؤال", "confidence": 0.5,
            "evidence": [{"pattern": "ليه", "weight": 1.3, "position": 0}],
        },
        "dialect": {"label": dialect, "label_ar": "مصري", "confidence": 0.6, "evidence": ["مش"]},
        "transcript": hook_text,
    }


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "bank.json")
        bank = Bank(self.path)
        bank.add(sample("ليه بتدفع كتير؟"))
        bank.add(sample("3 أخطاء بتخليك تخسر", "number"))
        bank.add(sample("Stop scrolling", "pattern_interrupt", "en", "english"))
        bank.save()
        self.ids = [entry["id"] for entry in bank.entries]

    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_search_prints_a_match(self):
        code, out, _err = self.run_cli(["search", "بتدفع", "--bank", self.path])
        self.assertEqual(code, 0)
        self.assertIn(self.ids[0], out)
        self.assertIn("match", out)
        self.assertIn("1 of 3 hooks", out)

    def test_search_without_a_match_exits_one(self):
        code, out, _err = self.run_cli(["search", "zzzz", "--bank", self.path])
        self.assertEqual(code, 1)
        self.assertIn("no hooks match", out)

    def test_search_with_an_empty_query_exits_two(self):
        code, _out, err = self.run_cli(["search", "  ", "--bank", self.path])
        self.assertEqual(code, 2)
        self.assertIn("nothing to search", err)

    def test_search_json(self):
        code, out, _err = self.run_cli(["search", "بتدفع", "--bank", self.path, "--json"])
        self.assertEqual(code, 0)
        self.assertIn('"score"', out)
        self.assertIn(self.ids[0], out)

    def test_stats(self):
        code, out, _err = self.run_cli(["stats", "--bank", self.path])
        self.assertEqual(code, 0)
        self.assertIn("hooks    : 3", out)
        self.assertIn("types    : question 1", out)
        self.assertIn("newest 3:", out)

    def test_export_writes_both_files(self):
        out_dir = os.path.join(self.tmp, "exports")
        code, out, _err = self.run_cli(["export", "--bank", self.path, "--out", out_dir])
        self.assertEqual(code, 0)
        self.assertIn("hook-bank.csv", out)
        self.assertTrue(os.path.exists(os.path.join(out_dir, "hook-bank.csv")))
        self.assertTrue(os.path.exists(os.path.join(out_dir, "hook-bank.md")))

    def test_compare(self):
        code, out, _err = self.run_cli(["compare", self.ids[0], self.ids[1], "--bank", self.path])
        self.assertEqual(code, 0)
        self.assertIn(self.ids[0], out)
        self.assertIn(self.ids[1], out)
        self.assertIn("hook evidence", out)

    def test_compare_with_an_unknown_id_exits_two(self):
        code, _out, err = self.run_cli(["compare", "hk-nope", self.ids[0], "--bank", self.path])
        self.assertEqual(code, 2)
        self.assertIn("no hook with id", err)


if __name__ == "__main__":
    unittest.main()
