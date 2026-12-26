import os
import tempfile
import unittest

from hooklab.bank import Bank


def sample(hook_text, hook_type="question", language="ar", dialect="egyptian", created_at="2026-12-26T01:00:00Z"):
    return {
        "schema": 1,
        "created_at": created_at,
        "language": language,
        "source": {"url": "https://example.com/reel/1", "platform": "instagram"},
        "hook": {"text": hook_text, "type": hook_type, "confidence": 0.5},
        "dialect": {"label": dialect, "confidence": 0.6},
        "transcript": hook_text,
    }


class StatsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.bank = Bank(os.path.join(self.tmp, "bank.json"))

    def test_counts_by_type_dialect_and_language(self):
        self.bank.add(sample("ليه بتدفع؟", "question", "ar", "egyptian"))
        self.bank.add(sample("شو هيدا", "comparison", "ar", "levantine"))
        self.bank.add(sample("Stop scrolling", "pattern_interrupt", "en", "english"))
        stats = self.bank.stats()
        self.assertEqual(stats["count"], 3)
        self.assertEqual(stats["by_type"]["question"], 1)
        self.assertEqual(stats["by_dialect"]["levantine"], 1)
        self.assertEqual(stats["by_language"], {"ar": 2, "en": 1})

    def test_recent_puts_the_newest_first(self):
        self.bank.add(sample("قديم", created_at="2026-12-24T10:00:00Z"))
        self.bank.add(sample("جديد", created_at="2026-12-26T01:00:00Z"))
        self.bank.add(sample("وسط", created_at="2026-12-25T10:00:00Z"))
        recent = self.bank.recent(2)
        self.assertEqual([e["hook"]["text"] for e in recent], ["جديد", "وسط"])

    def test_recent_breaks_a_tie_by_file_order(self):
        self.bank.add(sample("اول", created_at="2026-12-26T01:00:00Z"))
        self.bank.add(sample("تاني", created_at="2026-12-26T01:00:00Z"))
        self.assertEqual(self.bank.recent(1)[0]["hook"]["text"], "تاني")

    def test_recent_on_an_empty_bank(self):
        self.assertEqual(self.bank.recent(), [])

    def test_stats_of_an_empty_bank(self):
        stats = self.bank.stats()
        self.assertEqual(stats["count"], 0)
        self.assertEqual(stats["by_type"], {})


if __name__ == "__main__":
    unittest.main()
