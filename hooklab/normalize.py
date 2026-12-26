"""Arabic text normalisation.

Every classifier in this package matches on the output of :func:`normalize`,
so the pattern files never have to repeat spelling variants.
"""

from __future__ import annotations

import re
import unicodedata
from typing import List

# Harakat, Quranic marks and the superscript alef.
_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
_TATWEEL = "\u0640"
_ARABIC_INDIC = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")

_LETTER_MAP = {
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ى": "ي", "ئ": "ي", "ؤ": "و", "ة": "ه",
    "گ": "ك", "ک": "ك", "ڤ": "ف", "چ": "ج", "پ": "ب",
}

_WHITESPACE = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Return a canonical, lowercase, punctuation-free form of ``text``."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    text = text.translate(_ARABIC_INDIC)
    text = _DIACRITICS.sub("", text)
    text = text.replace(_TATWEEL, "")
    text = "".join(_LETTER_MAP.get(ch, ch) for ch in text)
    # Keep letters and digits, drop every kind of punctuation and symbol.
    # Arabic punctuation (، ؛ ؟ ٪) is its own Unicode block, so a plain
    # regex over the Arabic range would keep it and glue it to the word.
    cleaned = []
    for ch in text:
        if ch.isspace():
            cleaned.append(" ")
            continue
        category = unicodedata.category(ch)
        if category[0] == "M":
            continue
        cleaned.append(ch if category[0] in ("L", "N") else " ")
    return _WHITESPACE.sub(" ", "".join(cleaned)).strip().lower()


def tokens(text: str) -> List[str]:
    """Normalised whitespace tokens."""
    norm = normalize(text)
    return norm.split(" ") if norm else []


def has_digit(text: str) -> bool:
    return any(ch.isdigit() for ch in text or "")


def latin_ratio(text: str) -> float:
    """Share of tokens written in Latin script, a cheap code-switching signal."""
    toks = tokens(text)
    if not toks:
        return 0.0
    latin = sum(1 for t in toks if re.search(r"[a-z]", t))
    return round(latin / len(toks), 3)
