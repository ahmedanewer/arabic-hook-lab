import unittest

from hooklab.normalize import normalize, tokens, has_digit, latin_ratio


class NormalizeTests(unittest.TestCase):
    def test_strips_diacritics_and_tatweel(self):
        self.assertEqual(normalize("كَتَبَ"), "كتب")
        self.assertEqual(normalize("مـــش"), "مش")

    def test_unifies_letters(self):
        self.assertEqual(normalize("أحمد"), "احمد")
        self.assertEqual(normalize("إيه"), "ايه")
        self.assertEqual(normalize("مدرسة"), "مدرسه")
        self.assertEqual(normalize("على"), "علي")

    def test_removes_punctuation_and_lowercases(self):
        self.assertEqual(normalize("Stop! Wait?"), "stop wait")
        self.assertEqual(tokens("ليه، بتدفع؟"), ["ليه", "بتدفع"])

    def test_arabic_indic_digits(self):
        self.assertEqual(normalize("٣ أخطاء"), "3 اخطاء")
        self.assertTrue(has_digit("٢٠ ريال"))

    def test_latin_ratio(self):
        self.assertAlmostEqual(latin_ratio("hello world"), 1.0)
        self.assertAlmostEqual(latin_ratio("عطر perfume"), 0.5)


if __name__ == "__main__":
    unittest.main()
