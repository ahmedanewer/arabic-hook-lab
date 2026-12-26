import os
import tempfile
import unittest

from hooklab.bank import Bank
from hooklab.search import search, token_score


def sample(hook_text, hook_type="question", language="ar", dialect="egyptian",
           transcript=None, confidence=0.5):
    return {
        "schema": 1,
        "language": language,
        "source": {"url": "https://example.com/reel/1", "platform": "instagram"},
        "hook": {"text": hook_text, "type": hook_type, "confidence": confidence},
        "dialect": {"label": dialect, "confidence": 0.6},
        "transcript": hook_text if transcript is None else transcript,
    }


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.bank = Bank(os.path.join(self.tmp, "bank.json"))
        self.bank.add(sample("ليه بتدفع 500 درهم على عطر ومش عارف ريحته؟"))
        self.bank.add(sample("3 أخطاء بتخليك تخسر فلوسك في العطور", "number", confidence=0.4))
        self.bank.add(sample("Stop scrolling, nobody tells you this about perfume",
                             "pattern_interrupt", "en", "english", confidence=0.7))

    def ids(self, matches):
        return [m.entry["id"] for m in matches]

    def test_finds_the_hook_by_its_words(self):
        matches = search(self.bank, "بتدفع")
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].field, "hook")
        self.assertIn("بتدفع", matches[0].tokens)

    def test_diacritics_and_alef_forms_do_not_matter(self):
        plain = search(self.bank, "ليه بتدفع")
        noisy = search(self.bank, "لِيَه بِتدْفَع")
        self.assertEqual(self.ids(plain), self.ids(noisy))

    def test_arabic_indic_digits_match(self):
        self.assertTrue(search(self.bank, "٣ اخطاء"))
        self.assertTrue(search(self.bank, "3 أخطاء"))

    def test_particle_prefix_is_stripped(self):
        # The bank has "ومش"; searching "مش" has to find it.
        self.assertTrue(search(self.bank, "مش عارف"))

    def test_english_query(self):
        matches = search(self.bank, "stop scrolling")
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].entry["language"], "en")

    def test_transcript_is_searched_too(self):
        self.bank.add(sample("hello there", "statement", "en", "english",
                             transcript="this clip explains how to build a perfume business"))
        matches = search(self.bank, "perfume business")
        fields = {m.field for m in matches}
        self.assertIn("transcript", fields)
        found = [m for m in matches if m.field == "transcript"]
        self.assertEqual(len(found), 1)

    def test_hook_text_outranks_the_transcript(self):
        self.bank.add(sample("perfume shop", "statement", "en", "english",
                             transcript="a long transcript that says perfume over and over perfume"))
        matches = search(self.bank, "perfume")
        self.assertEqual(matches[0].field, "hook")

    def test_best_match_first(self):
        matches = search(self.bank, "بتخليك تخسر فلوسك")
        self.assertEqual(matches[0].entry["hook"]["type"], "number")

    def test_filters(self):
        self.assertTrue(search(self.bank, "perfume", language="en"))
        self.assertFalse(search(self.bank, "perfume", language="ar"))
        self.assertFalse(search(self.bank, "perfume", hook_type="number"))
        self.assertFalse(search(self.bank, "perfume", dialect="egyptian"))

    def test_limit(self):
        self.assertEqual(len(search(self.bank, "perfume", limit=1)), 1)

    def test_no_match_is_an_empty_list(self):
        self.assertEqual(search(self.bank, "zzzzz"), [])

    def test_empty_query_is_rejected(self):
        with self.assertRaises(ValueError):
            search(self.bank, "   ")

    def test_token_score_steps(self):
        self.assertEqual(token_score("بتدفع", "بتدفع"), 1.0)
        self.assertGreater(token_score("مش", "ومش"), 0.5)
        self.assertEqual(token_score("بتدفع", "بتد"), 0.0)


if __name__ == "__main__":
    unittest.main()
