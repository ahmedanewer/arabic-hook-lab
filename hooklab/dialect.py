"""Arabic dialect detection.

The labels cover the three dialects most Arabic short-form marketing is
written in (Egyptian, Gulf, Levantine) plus Iraqi, Maghrebi and formal Arabic,
because a reel from Casablanca or Baghdad should not be forced into one of the
first three. Results always carry the markers that fired, so a wrong call is
easy to see and easy to fix in ``data/hook_patterns.json``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

from .lexicon import book
from .normalize import latin_ratio, normalize

UNKNOWN = "unclear"


@dataclass
class DialectResult:
    label: str
    label_ar: str
    confidence: float
    scores: Dict[str, float]
    evidence: Dict[str, List[str]] = field(default_factory=dict)
    runner_up: str | None = None
    mixed: bool = False
    latin_ratio: float = 0.0

    def as_dict(self) -> Dict[str, object]:
        return {
            "label": self.label,
            "label_ar": self.label_ar,
            "confidence": self.confidence,
            "runner_up": self.runner_up,
            "mixed": self.mixed,
            "latin_ratio": self.latin_ratio,
            "scores": {k: round(v, 2) for k, v in sorted(self.scores.items(), key=lambda kv: -kv[1])},
            "evidence": self.evidence,
        }


def classify(text: str, language: str = "") -> DialectResult:
    """Return the most likely dialect for ``text``.

    Arabic is split into dialects; English is reported as its own label so a
    mixed bank stays readable instead of forcing English into an Arabic label.
    """
    if language == "en":
        ratio = latin_ratio(text)
        return DialectResult("english", "إنجليزي", round(0.6 + 0.4 * ratio, 2), {}, {}, None, False, ratio)

    patterns = book()
    norm = normalize(text)
    toks = norm.split(" ") if norm else []
    if not toks:
        return DialectResult(UNKNOWN, "غير محدد", 0.0, {}, {}, None, False, 0.0)

    scores: Dict[str, float] = {}
    evidence: Dict[str, List[str]] = {}
    for name, pset in patterns.dialects.items():
        hits = pset.match(toks)
        if not hits:
            continue
        # A marker that appears twice is not twice the evidence.
        seen: Dict[str, float] = {}
        for pattern, weight, _pos in hits:
            seen[pattern] = max(seen.get(pattern, 0.0), weight)
        score = sum(seen.values())
        scores[name] = round(score, 2)
        evidence[name] = sorted(seen, key=lambda p: -seen[p])[:6]

    if not scores:
        return DialectResult(UNKNOWN, "غير محدد", 0.0, {}, {}, None, False, latin_ratio(text))

    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    top_name, top_score = ranked[0]
    runner_up, runner_score = ranked[1] if len(ranked) > 1 else (None, 0.0)
    total = sum(scores.values())

    share = top_score / total if total else 0.0
    absolute = top_score / (top_score + 2.5)
    confidence = round(absolute * (0.5 + 0.5 * share), 2)
    mixed = runner_up is not None and runner_score >= 0.7 * top_score

    return DialectResult(
        label=top_name,
        label_ar=patterns.dialects[top_name].label_ar,
        confidence=confidence,
        scores=scores,
        evidence=evidence,
        runner_up=runner_up,
        mixed=mixed,
        latin_ratio=latin_ratio(text),
    )


def labels() -> Dict[str, str]:
    out = {name: pset.label_ar for name, pset in book().dialects.items()}
    out[UNKNOWN] = "غير محدد"
    return out
