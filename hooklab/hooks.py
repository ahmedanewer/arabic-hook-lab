"""Hook-type classification.

The classifier scores six hook families over the words spoken in the first
seconds of a video. It is deliberately transparent: every result carries the
patterns that fired, where they fired, and a confidence, so a human can check
the call instead of trusting a black box.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List

from .lexicon import book
from .normalize import has_digit, normalize

DEFAULT_WINDOW_S = 3.0
# Words spoken a little after the window still say something about the hook,
# so they are scored at a discount instead of being ignored.
CONTEXT_DISCOUNT = 0.35
FALLBACK = "statement"


@dataclass
class HookHit:
    pattern: str
    weight: float
    position: int

    def as_dict(self) -> Dict[str, object]:
        return {"pattern": self.pattern, "weight": round(self.weight, 2), "position": self.position}


@dataclass
class HookResult:
    label: str
    label_ar: str
    confidence: float
    scores: Dict[str, float]
    evidence: Dict[str, List[HookHit]] = field(default_factory=dict)
    also: List[str] = field(default_factory=list)
    text: str = ""

    def as_dict(self) -> Dict[str, object]:
        return {
            "label": self.label,
            "label_ar": self.label_ar,
            "confidence": self.confidence,
            "scores": {k: round(v, 3) for k, v in sorted(self.scores.items(), key=lambda kv: -kv[1])},
            "also": self.also,
            "evidence": {k: [h.as_dict() for h in v] for k, v in self.evidence.items()},
            "text": self.text,
        }


def _position_factor(position: int, total: int) -> float:
    """Words at the very front of the hook carry the most weight."""
    if total <= 1:
        return 1.0
    return max(0.55, 1.0 - 0.09 * position)


def classify(hook_text: str, context_text: str = "") -> HookResult:
    """Classify the hook spoken in ``hook_text``.

    ``context_text`` is the rest of the opening line; matches there are counted
    at a discount so a later sentence cannot outvote the first three seconds.
    """
    patterns = book()
    norm_tokens = normalize(hook_text).split(" ") if normalize(hook_text) else []
    ctx_tokens = normalize(context_text).split(" ") if context_text else []
    if not norm_tokens and not ctx_tokens:
        return HookResult(FALLBACK, "خبر", 0.0, {}, {}, [], hook_text)

    scores: Dict[str, float] = {}
    evidence: Dict[str, List[HookHit]] = {}

    total = max(1, len(norm_tokens))
    for name, pset in patterns.hooks.items():
        score = 0.0
        hits: List[HookHit] = []
        for pattern, weight, position in pset.match(norm_tokens):
            weighted = weight * _position_factor(position, total)
            score += weighted
            hits.append(HookHit(pattern, weighted, position))
        if ctx_tokens:
            for pattern, weight, position in pset.match(ctx_tokens):
                weighted = weight * CONTEXT_DISCOUNT
                score += weighted
                hits.append(HookHit(pattern, weighted, len(norm_tokens) + position))
        if hits:
            scores[name] = round(score, 3)
            evidence[name] = sorted(hits, key=lambda h: -h.weight)[:6]

    # A question mark, a digit or a percentage in the hook text is direct evidence
    # the transcript alone cannot always carry.
    if "?" in hook_text or "؟" in hook_text:
        scores["question"] = scores.get("question", 0.0) + 1.2
    if has_digit(hook_text):
        scores["number"] = scores.get("number", 0.0) + 1.2
    if re.search(r"\d+\s*%", hook_text):
        scores["number"] = scores.get("number", 0.0) + 0.8

    if not scores:
        return HookResult(FALLBACK, "خبر", 0.0, {}, {}, [], hook_text)

    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    top_name, top_score = ranked[0]
    total_score = sum(scores.values())
    share = top_score / total_score if total_score else 0.0

    # Blend absolute evidence with how clearly it beats the runner-up, so one
    # weak hit does not read as a confident call.
    absolute = top_score / (top_score + 2.0)
    confidence = round(absolute * (0.45 + 0.55 * share), 2)

    also = [name for name, score in ranked[1:] if score >= max(1.0, 0.55 * top_score)]
    label_ar = patterns.hooks[top_name].label_ar
    return HookResult(top_name, label_ar, confidence, scores, evidence, also, hook_text)


def labels() -> Dict[str, str]:
    """All hook labels the classifier can return, English name to Arabic label."""
    out = {name: pset.label_ar for name, pset in book().hooks.items()}
    out[FALLBACK] = "خبر"
    return out
