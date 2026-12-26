import unittest

from hooklab.dialect import classify


class DialectTests(unittest.TestCase):
    def test_egyptian(self):
        result = classify("احنا كده مش عايزين ندفع اوي، خلي بالك")
        self.assertEqual(result.label, "egyptian")
        self.assertTrue(result.evidence["egyptian"])

    def test_gulf(self):
        result = classify("وش رايك بهالعطر، والله وايد حلو الحين")
        self.assertEqual(result.label, "gulf")

    def test_levantine(self):
        result = classify("شو هيدا العطر، منيح كتير عنجد")
        self.assertEqual(result.label, "levantine")

    def test_english_is_its_own_label(self):
        result = classify("This perfume lasts all day", language="en")
        self.assertEqual(result.label, "english")
        self.assertGreater(result.confidence, 0.5)

    def test_unclear_on_empty(self):
        self.assertEqual(classify("").label, "unclear")

    def test_prefixes_are_handled(self):
        # "ومش" and "وبتاع" carry the same markers as "مش" and "بتاع".
        with_prefix = classify("ومش عارف ليه وبتاع ايه")
        without = classify("مش عارف ليه بتاع ايه")
        self.assertEqual(with_prefix.label, without.label)


if __name__ == "__main__":
    unittest.main()
