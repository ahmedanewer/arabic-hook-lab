"""Spoken-language detection.

Whisper reports a language, but on a three-second clip it is not always sure,
and on screen text or a music-only reel it has nothing to work with. This module
gives a cheap second opinion from the script of the transcript itself.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

ARABIC_CHARS = re.compile(r"[\u0600-\u06FF]")
LATIN_CHARS = re.compile(r"[A-Za-z]")


@dataclass
class LanguageResult:
    code: str          # "ar", "en" or "und" (undetermined)
    label: str
    confidence: float
    arabic_chars: int
    latin_chars: int

    def as_dict(self):
        return {
            "code": self.code,
            "label": self.label,
            "confidence": self.confidence,
            "arabic_chars": self.arabic_chars,
            "latin_chars": self.latin_chars,
        }


def detect(text: str) -> LanguageResult:
    arabic = len(ARABIC_CHARS.findall(text or ""))
    latin = len(LATIN_CHARS.findall(text or ""))
    total = arabic + latin
    if total == 0:
        return LanguageResult("und", "undetermined", 0.0, 0, 0)
    if arabic >= latin:
        return LanguageResult("ar", "Arabic", round(arabic / total, 2), arabic, latin)
    return LanguageResult("en", "English", round(latin / total, 2), arabic, latin)
