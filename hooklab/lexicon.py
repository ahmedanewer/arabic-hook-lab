"""Loading and matching of the pattern files in ``data/``."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from .normalize import normalize

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
PATTERNS_FILE = DATA_DIR / "hook_patterns.json"


# Arabic attaches short particles to the front of a word. Matching "مش"
# inside "ومش" and "بتاع" inside "وبتاع" is the difference between a working
# classifier and one that misses half of a spoken sentence.
_PREFIXES = ("وال", "بال", "فال", "كال", "ال", "و", "ف", "ب", "ل")


def strip_prefix(token: str) -> str:
    for prefix in _PREFIXES:
        if token.startswith(prefix) and len(token) - len(prefix) >= 2:
            return token[len(prefix):]
    return token


class PatternSet:
    """A weighted pattern table, matched as token n-grams."""

    def __init__(self, name: str, label_ar: str, patterns: Dict[str, float], description: str = ""):
        self.name = name
        self.label_ar = label_ar
        self.description = description
        self.patterns: Dict[str, float] = {}
        for raw, weight in patterns.items():
            key = normalize(raw)
            if key:
                self.patterns[key] = float(weight)
        self._max_len = max((len(p.split()) for p in self.patterns), default=1)

    def match(self, norm_tokens: List[str]) -> List[Tuple[str, float, int]]:
        """Return ``(pattern, weight, token_position)`` for every hit."""
        hits: List[Tuple[str, float, int]] = []
        n = len(norm_tokens)
        for i in range(n):
            for size in range(1, self._max_len + 1):
                if i + size > n:
                    break
                window = norm_tokens[i:i + size]
                key = " ".join(window)
                weight = self.patterns.get(key)
                if weight is None:
                    stripped = strip_prefix(window[0])
                    if stripped != window[0]:
                        key = " ".join([stripped] + window[1:])
                        weight = self.patterns.get(key)
                if weight is not None:
                    hits.append((key, weight, i))
        return hits


class PatternBook:
    """All hook and dialect patterns, loaded once from ``data/hook_patterns.json``."""

    def __init__(self, path: Path = PATTERNS_FILE):
        with open(path, encoding="utf-8") as fh:
            raw = json.load(fh)
        self.version = raw.get("version", 1)
        self.hooks: Dict[str, PatternSet] = {
            name: PatternSet(name, spec.get("label_ar", name), spec.get("patterns", {}), spec.get("description", ""))
            for name, spec in raw.get("hooks", {}).items()
        }
        self.dialects: Dict[str, PatternSet] = {
            name: PatternSet(name, spec.get("label_ar", name), spec.get("patterns", {}), spec.get("description", ""))
            for name, spec in raw.get("dialects", {}).items()
        }

    def hook_names(self) -> Iterable[str]:
        return self.hooks.keys()

    def dialect_names(self) -> Iterable[str]:
        return self.dialects.keys()


_BOOK: PatternBook | None = None


def book() -> PatternBook:
    global _BOOK
    if _BOOK is None:
        _BOOK = PatternBook()
    return _BOOK
