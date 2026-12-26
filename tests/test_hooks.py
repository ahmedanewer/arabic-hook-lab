import unittest

from hooklab.hooks import classify, labels


class HookTests(unittest.TestCase):
    def test_question_arabic(self):
        result = classify("ليه بتدفع 500 درهم على عطر ومش عارف ريحته؟")
        self.assertEqual(result.label, "question")
        self.assertGreater(result.confidence, 0.2)

    def test_question_english(self):
        result = classify("Why does your perfume disappear after two hours?")
        self.assertEqual(result.label, "question")

    def test_loss_framing(self):
        result = classify("3 أخطاء بتخليك تخسر فلوسك في العطور")
        self.assertIn(result.label, ("loss_framing", "number"))

    def test_objection(self):
        result = classify("الناس بتقول العطور الغالية بتعيش أكتر، ده مش صح")
        self.assertEqual(result.label, "objection")

    def test_pattern_interrupt_english(self):
        result = classify("Stop scrolling, nobody tells you this about perfume")
        self.assertEqual(result.label, "pattern_interrupt")

    def test_comparison_english(self):
        result = classify("This is better than the 300 dollar bottle")
        self.assertIn("comparison", result.scores)

    def test_statement_fallback(self):
        result = classify("مرحبا اسمي ديفيد")
        self.assertEqual(result.label, "statement")
        self.assertEqual(result.confidence, 0.0)

    def test_empty_input(self):
        self.assertEqual(classify("").label, "statement")

    def test_evidence_is_reported(self):
        result = classify("استنى قبل ما تشتري")
        self.assertTrue(result.evidence)
        self.assertTrue(result.evidence["pattern_interrupt"][0].pattern)

    def test_labels_cover_every_type(self):
        found = labels()
        for name in ("question", "number", "comparison", "loss_framing", "objection", "pattern_interrupt"):
            self.assertIn(name, found)


if __name__ == "__main__":
    unittest.main()
