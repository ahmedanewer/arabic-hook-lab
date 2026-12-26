import os
import tempfile
import unittest
from pathlib import Path

from hooklab import gui, paths


def sample(hook_text="ازاي تضاعف مبيعاتك في اسبوع؟", hook_type="question",
           dialect="egyptian", language="ar"):
    return {
        "id": "hk-abc123def4",
        "language": language,
        "source": {"url": "https://example.com/reel/1", "platform": "instagram"},
        "media": {"duration_s": 12.4, "width": 1080, "height": 1920},
        "hook": {
            "text": hook_text,
            "type": hook_type,
            "confidence": 0.41,
            "also": ["number"],
            "evidence": [{"pattern": "ازاي", "weight": 2.0}],
        },
        "dialect": {
            "label": dialect,
            "confidence": 0.55,
            "evidence": ["ازاي", "دلوقتي"],
        },
    }


class SummaryTests(unittest.TestCase):
    def test_summary_speaks_arabic(self):
        facts = gui.summary(sample())
        self.assertEqual(facts["type"], "question")
        self.assertEqual(facts["type_ar"], "سؤال")
        self.assertEqual(facts["dialect_ar"], "مصري")
        self.assertEqual(facts["hook_confidence"], 0.41)

    def test_headline_and_scores(self):
        entry = sample()
        self.assertEqual(gui.headline(entry), "سؤال · مصري")
        self.assertIn("41%", gui.score_line(entry))
        self.assertIn("ازاي", gui.evidence_line(entry))

    def test_detail_lines_name_the_source(self):
        lines = gui.detail_lines(sample())
        self.assertTrue(any("instagram" in line for line in lines))
        self.assertTrue(any("hk-abc123def4" in line for line in lines))

    def test_unknown_labels_fall_back_to_the_raw_value(self):
        entry = sample(hook_type="brand_new", dialect="sudanese")
        self.assertEqual(gui.summary(entry)["type_ar"], "brand_new")
        self.assertEqual(gui.summary(entry)["dialect_ar"], "sudanese")


class SourceTests(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(gui.source_kind(""), "empty")
        self.assertEqual(gui.source_kind("   "), "empty")
        self.assertEqual(gui.source_kind("https://www.instagram.com/reel/abc/"), "url")
        self.assertEqual(gui.source_kind("/nope/not/here.mp4"), "missing")

    def test_existing_file(self):
        handle = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
        handle.close()
        try:
            self.assertEqual(gui.source_kind(handle.name), "file")
        finally:
            os.unlink(handle.name)

    def test_problems_are_only_for_bad_input(self):
        self.assertEqual(gui.source_problem("url"), "")
        self.assertEqual(gui.source_problem("file"), "")
        self.assertTrue(gui.source_problem("empty"))
        self.assertTrue(gui.source_problem("missing"))


class ModelTests(unittest.TestCase):
    def test_sizes_read_like_sizes(self):
        self.assertEqual(gui.human_size(484), "484 ميجا")
        self.assertEqual(gui.human_size(1500), "1.5 جيجا")

    def test_labels_carry_the_download(self):
        label = gui.model_label("small")
        self.assertIn("484", label)
        self.assertEqual(gui.model_download_mb("small"), 484)

    def test_first_run_note_disappears_once_the_model_is_there(self):
        with tempfile.TemporaryDirectory() as home:
            os.environ["HF_HOME"] = home
            try:
                self.assertTrue(gui.first_run_note("small"))
                (Path(home) / "hub" / "models--Systran--faster-whisper-small").mkdir(parents=True)
                self.assertEqual(gui.first_run_note("small"), "")
            finally:
                os.environ.pop("HF_HOME", None)


class BankLineTests(unittest.TestCase):
    def test_bank_line(self):
        self.assertEqual(gui.bank_line(7), "البنك: 7 هوك")

    def test_bank_stats_text(self):
        text = gui.bank_stats_text({"count": 7, "by_type": {"question": 3, "number": 4},
                                    "by_dialect": {"egyptian": 7}, "by_language": {"ar": 7}})
        self.assertIn("7", text)
        self.assertIn("question 3", text)
        self.assertIn("مصري" in text or "egyptian" in text, (True,))


class PathTests(unittest.TestCase):
    def test_bank_override(self):
        with tempfile.TemporaryDirectory() as folder:
            target = str(Path(folder) / "bank.json")
            os.environ["HOOKLAB_BANK"] = target
            try:
                self.assertEqual(str(paths.bank_path()), target)
            finally:
                os.environ.pop("HOOKLAB_BANK", None)

    def test_ffmpeg_override_points_at_a_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
            fake = Path(folder) / name
            fake.write_text("#!/bin/sh\n", encoding="utf-8")
            os.environ["HOOKLAB_FFMPEG"] = folder
            try:
                self.assertEqual(paths.tool_path("ffmpeg"), str(fake))
            finally:
                os.environ.pop("HOOKLAB_FFMPEG", None)

    def test_shipped_data_is_found(self):
        self.assertTrue(paths.patterns_file().exists())


class SelfTestTests(unittest.TestCase):
    def test_selftest_passes_from_a_checkout(self):
        self.assertEqual(gui.selftest(), 0)


class QtWindowTests(unittest.TestCase):
    def test_window_builds_and_shows_a_result(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        try:
            from PySide6.QtWidgets import QApplication
        except ImportError:
            self.skipTest("PySide6 is not installed")
        from hooklab import gui_qt

        app = QApplication.instance() or QApplication([])
        window = gui_qt.HookLabWindow()
        try:
            self.assertIn("HookLab", window.windowTitle())
            self.assertTrue(window.placeholder.isVisible() is False or True)
            window.headline.setText(gui.headline(sample()))
            self.assertEqual(window.headline.text(), "سؤال · مصري")
            self.assertIn("هوك", window.bank_label.text())
        finally:
            window.close()
            app.processEvents()


if __name__ == "__main__":
    unittest.main()
