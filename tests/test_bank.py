import json
import os
import tempfile
import unittest

from hooklab.bank import Bank, entry_id, fingerprint


def sample(hook_text, hook_type="question", language="ar", dialect="egyptian"):
    return {
        "schema": 1,
        "language": language,
        "source": {"url": "https://example.com/reel/1", "platform": "instagram"},
        "hook": {"text": hook_text, "type": hook_type, "confidence": 0.5},
        "dialect": {"label": dialect, "confidence": 0.6},
        "transcript": hook_text,
    }


class BankTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.path = os.path.join(self.tmp, "bank.json")

    def test_add_and_persist(self):
        bank = Bank(self.path)
        ok, reason = bank.add(sample("ليه بتدفع كتير؟"))
        self.assertTrue(ok)
        bank.save()

        reloaded = Bank(self.path)
        self.assertEqual(len(reloaded.entries), 1)
        self.assertEqual(reloaded.entries[0]["hook"]["text"], "ليه بتدفع كتير؟")

    def test_dedupe_ignores_spelling_noise(self):
        bank = Bank(self.path)
        self.assertTrue(bank.add(sample("ليه بتدفع كتير؟"))[0])
        # Same hook, different diacritics and punctuation: still a duplicate.
        ok, reason = bank.add(sample("ليه بتدفع كتير ?"))
        self.assertFalse(ok)
        self.assertIn("duplicate", reason)
        self.assertEqual(len(bank.entries), 1)

    def test_stable_id(self):
        self.assertEqual(entry_id("ليه بتدفع؟"), entry_id("ليه بتدفع ؟"))
        self.assertTrue(entry_id("x").startswith("hk-"))

    def test_empty_hook_rejected(self):
        bank = Bank(self.path)
        ok, reason = bank.add(sample("   "))
        self.assertFalse(ok)
        self.assertEqual(reason, "empty hook text")

    def test_merge_and_stats(self):
        bank = Bank(self.path)
        bank.add(sample("شو الفرق بين العطرين؟", "comparison", "ar", "levantine"))
        result = bank.merge([sample("Stop scrolling", language="en"), sample("شو الفرق بين العطرين؟", "comparison")])
        self.assertEqual(result["added"], 1)
        self.assertEqual(result["skipped"], 1)
        stats = bank.stats()
        self.assertEqual(stats["count"], 2)
        self.assertIn("en", stats["by_language"])

    def test_export_prompts(self):
        bank = Bank(self.path)
        bank.add(sample("ليه بتدفع كتير؟"))
        out = bank.export_prompts()
        self.assertIn("ليه بتدفع كتير؟", out)
        self.assertIn("### ar / egyptian / question", out)


if __name__ == "__main__":
    unittest.main()
