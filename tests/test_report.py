import unittest

from hooklab.report import render_markdown


class ReportTests(unittest.TestCase):
    def test_renders_key_fields(self):
        entry = {
            "id": "hk-test",
            "language": "ar",
            "source": {"platform": "tiktok", "url": "https://example.com/v/1"},
            "media": {"duration_s": 21.0, "width": 1080, "height": 1920},
            "hook": {"text": "استنى قبل ما تشتري", "type": "pattern_interrupt", "confidence": 0.6,
                     "also": [], "evidence": [{"pattern": "استني"}]},
            "dialect": {"label": "egyptian", "confidence": 0.5, "evidence": ["مش"]},
            "delivery": {"first_word_s": 0.2, "words_per_minute": 180.0, "speech_in_first_second": True},
            "visual": {"cuts_in_hook": 2, "brightness": 0.4, "motion": 0.1},
            "transcript": "استنى قبل ما تشتري العطر",
        }
        md = render_markdown(entry)
        self.assertIn("hk-test", md)
        self.assertIn("قطع النمط", md)
        self.assertIn("مصري", md)
        self.assertIn("استنى قبل ما تشتري العطر", md)


if __name__ == "__main__":
    unittest.main()
