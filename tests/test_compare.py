import os
import tempfile
import unittest

from hooklab.bank import Bank
from hooklab.compare import compare, find, render, shared


def sample(hook_text, hook_type="question", language="ar", dialect="egyptian", markers=("مش",)):
    return {
        "schema": 1,
        "language": language,
        "source": {"url": "https://example.com/reel/1", "platform": "instagram"},
        "hook": {
            "text": hook_text, "type": hook_type, "type_ar": "سؤال", "confidence": 0.5,
            "also": [], "evidence": [{"pattern": "ليه", "weight": 1.3, "position": 0}],
        },
        "dialect": {"label": dialect, "label_ar": "مصري", "confidence": 0.6, "evidence": list(markers)},
        "transcript": hook_text,
    }


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.bank = Bank(os.path.join(self.tmp, "bank.json"))
        self.bank.add(sample("ليه بتدفع كتير؟", "question", "ar", "egyptian", ("مش", "كده")))
        self.bank.add(sample("3 أخطاء بتخليك تخسر", "number", "ar", "egyptian", ("مش", "عشان")))
        self.bank.add(sample("Stop scrolling", "pattern_interrupt", "en", "english", ()))

    def test_find_by_id_and_prefix(self):
        first = self.bank.entries[0]["id"]
        self.assertEqual(find(self.bank, first).entry["id"], first)
        self.assertEqual(find(self.bank, first[:5]).entry["id"], first)

    def test_unknown_id_says_so(self):
        with self.assertRaises(LookupError):
            find(self.bank, "hk-nothing")

    def test_ambiguous_prefix_lists_the_candidates(self):
        # Every id starts with "hk-", so that prefix cannot pick one.
        with self.assertRaises(LookupError) as caught:
            find(self.bank, "hk-")
        self.assertIn("matches 3 hooks", str(caught.exception))

    def test_sides_carry_type_dialect_and_evidence(self):
        left, right = compare(self.bank, self.bank.entries[0]["id"], self.bank.entries[2]["id"])
        self.assertEqual(left.hook["type"], "question")
        self.assertEqual(right.hook["type"], "pattern_interrupt")
        self.assertEqual(left.dialect["label"], "egyptian")
        self.assertEqual(right.dialect["label"], "english")
        self.assertIn("ليه", left.evidence_text())
        data = left.as_dict()
        self.assertEqual(data["dialect"]["markers"], ["مش", "كده"])
        self.assertEqual(data["hook"]["evidence"][0]["pattern"], "ليه")

    def test_render_is_side_by_side(self):
        left, right = compare(self.bank, self.bank.entries[0]["id"], self.bank.entries[1]["id"])
        text = render(left, right, columns=100)
        self.assertIn(left.entry["id"], text)
        self.assertIn(right.entry["id"], text)
        self.assertIn("hook evidence", text)
        self.assertIn("question", text)
        self.assertIn("number", text)
        # Both ids sit on the heading line.
        heading = text.splitlines()[0]
        self.assertIn(left.entry["id"], heading)
        self.assertIn(right.entry["id"], heading)

    def test_shared_markers(self):
        left = find(self.bank, self.bank.entries[0]["id"])
        right = find(self.bank, self.bank.entries[1]["id"])
        self.assertEqual(shared(left, right), ["مش"])
        self.assertIn("مش", render(left, right, columns=100))


if __name__ == "__main__":
    unittest.main()
