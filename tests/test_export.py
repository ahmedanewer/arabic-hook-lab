import csv
import io
import os
import tempfile
import unittest

from hooklab.bank import Bank
from hooklab.export import COLUMNS, select, to_csv, to_markdown, write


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
        "dialect": {"label": dialect, "label_ar": "مصري", "confidence": 0.6, "evidence": ["مش", "كده"]},
        "transcript": hook_text,
    }


class ExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.bank = Bank(os.path.join(self.tmp, "bank.json"))
        self.bank.add(sample("ليه بتدفع كتير؟"))
        self.bank.add(sample("Hey, you there", "pattern_interrupt", "en", "english"))
        self.bank.add(sample("شو هيدا العطر", "comparison", "ar", "levantine"))

    def test_csv_header_and_rows(self):
        text = to_csv(self.bank.entries)
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(rows), 3)
        self.assertEqual(list(rows[0].keys()), COLUMNS)
        self.assertEqual(rows[0]["hook_text"], "ليه بتدفع كتير؟")
        self.assertEqual(rows[0]["hook_type"], "question")
        self.assertEqual(rows[0]["dialect"], "egyptian")

    def test_csv_quotes_a_comma(self):
        text = to_csv(self.bank.entries)
        self.assertIn('"Hey, you there"', text)
        self.assertEqual(len(list(csv.DictReader(io.StringIO(text)))), 3)

    def test_csv_carries_the_evidence(self):
        rows = list(csv.DictReader(io.StringIO(to_csv(self.bank.entries))))
        self.assertIn("ليه 1.3 @0", rows[0]["evidence"])
        self.assertIn("مش", rows[0]["dialect_evidence"])

    def test_markdown_is_a_table_with_a_summary(self):
        text = to_markdown(self.bank.entries, self.bank)
        self.assertIn("# arabic-hook-lab", text)
        self.assertIn("- hooks: 3", text)
        self.assertIn("| ID | Hook | Type | Dialect |", text)
        for entry in self.bank.entries:
            self.assertIn(entry["hook"]["text"], text)
        self.assertEqual(text.count("| hk-"), 3)

    def test_markdown_escapes_a_pipe(self):
        self.bank.add(sample("a | b"))
        text = to_markdown(self.bank.entries, self.bank)
        self.assertIn("a \\| b", text)

    def test_select_filters(self):
        self.assertEqual(len(select(self.bank.entries, dialect="levantine")), 1)
        self.assertEqual(len(select(self.bank.entries, language="en")), 1)
        self.assertEqual(len(select(self.bank.entries, limit=2)), 2)

    def test_write_makes_the_files(self):
        written = write(self.bank, out_dir=os.path.join(self.tmp, "exports"))
        self.assertTrue(os.path.exists(written["csv"]))
        self.assertTrue(os.path.exists(written["md"]))
        self.assertTrue(written["csv"].endswith("hook-bank.csv"))

    def test_write_can_pick_one_format(self):
        written = write(self.bank, out_dir=os.path.join(self.tmp, "one"), formats=("md",))
        self.assertEqual(list(written), ["md"])

    def test_write_rejects_an_unknown_format(self):
        with self.assertRaises(ValueError):
            write(self.bank, out_dir=self.tmp, formats=("xlsx",))


if __name__ == "__main__":
    unittest.main()
