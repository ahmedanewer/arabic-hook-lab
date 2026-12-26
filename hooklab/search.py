"""Searching the hook bank.

The bank is Arabic-first, so a search has to survive what Arabic does to
spelling: diacritics, the alef and yaa variants, ta marbuta, Arabic-Indic
digits, and the short particles Arabic glues to the front of a word ("ومش"
carries "مش"). Matching therefore runs on :func:`hooklab.normalize.normalize`
and :func:`hooklab.lexicon.strip_prefix`, the same two tools the classifier
uses, so a search behaves like the rest of the package instead of like a raw
string compare.

The hook text is what a search is usually after, so a hit there outranks the
same hit in the transcript.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .bank import Bank
from .lexicon import strip_prefix
from .normalize import normalize

EXACT = 1.0
PARTICLE = 0.85
STEM = 0.55
TRANSCRIPT_DISCOUNT = 0.85
# How much a hit on the hook text beats the same hit further down the transcript.
HOOK_BONUS = 0.05


def token_score(query_token: str, doc_token: str) -> float:
    """How well one query token matches one token of a hook.

    ``ومش`` answers to ``مش``, ``بيقولوا`` answers to ``يقول``, and anything
    shorter than three letters has to match exactly so a search for "في" does
    not come back with half the bank.
    """
    if query_token == doc_token:
        return EXACT
    if strip_prefix(doc_token) == query_token or strip_prefix(query_token) == doc_token:
        return PARTICLE
    if len(query_token) >= 3 and doc_token.startswith(query_token):
        return STEM
    return 0.0


def _score(query_norm: str, query_tokens: List[str], text: str) -> tuple:
    """Return ``(score, matched_tokens)`` for one field of one entry."""
    doc_norm = normalize(text)
    if not doc_norm:
        return 0.0, []
    doc_tokens = doc_norm.split(" ")
    total = 0.0
    matched: List[str] = []
    for token in query_tokens:
        best = max((token_score(token, doc) for doc in doc_tokens), default=0.0)
        total += best
        if best:
            matched.append(token)
    if not matched:
        return 0.0, []
    coverage = total / len(query_tokens)
    # A whole-phrase hit is worth more than the sum of its words.
    phrase = 0.5 if query_norm in doc_norm else 0.0
    return round(min(1.0, coverage + phrase), 3), matched


@dataclass
class Match:
    entry: Dict[str, object]
    score: float
    field: str
    tokens: List[str] = field(default_factory=list)

    @property
    def hook(self) -> Dict[str, object]:
        return self.entry.get("hook") or {}

    @property
    def dialect(self) -> Dict[str, object]:
        return self.entry.get("dialect") or {}

    def as_dict(self) -> Dict[str, object]:
        source = self.entry.get("source") or {}
        return {
            "id": self.entry.get("id"),
            "score": self.score,
            "field": self.field,
            "matched": self.tokens,
            "hook": {
                "text": self.hook.get("text", ""),
                "type": self.hook.get("type", ""),
                "type_ar": self.hook.get("type_ar", ""),
                "confidence": self.hook.get("confidence", 0.0),
            },
            "dialect": {
                "label": self.dialect.get("label", ""),
                "label_ar": self.dialect.get("label_ar", ""),
                "confidence": self.dialect.get("confidence", 0.0),
            },
            "language": self.entry.get("language", ""),
            "source": {"platform": source.get("platform", ""), "url": source.get("url", "")},
        }


def search(
    bank: Bank,
    query: str,
    limit: Optional[int] = None,
    hook_type: Optional[str] = None,
    dialect: Optional[str] = None,
    language: Optional[str] = None,
) -> List[Match]:
    """Search ``bank`` for ``query``, best match first.

    An empty query is an error rather than a match-everything search: it almost
    always means a shell quote went missing.
    """
    query_norm = normalize(query or "")
    if not query_norm:
        raise ValueError("nothing to search for: pass some text")

    query_tokens = query_norm.split(" ")
    results: List[Match] = []
    for entry in bank.entries:
        if hook_type and str((entry.get("hook") or {}).get("type")) != hook_type:
            continue
        if dialect and str((entry.get("dialect") or {}).get("label")) != dialect:
            continue
        if language and str(entry.get("language")) != language:
            continue

        hook = entry.get("hook") or {}
        hook_score, hook_tokens = _score(query_norm, query_tokens, str(hook.get("text", "")))
        text_score, text_tokens = _score(query_norm, query_tokens, str(entry.get("transcript", "")))
        text_score = round(text_score * TRANSCRIPT_DISCOUNT, 3)

        if not hook_score and not text_score:
            continue
        if hook_score >= text_score:
            score, tokens, where = round(min(1.0, hook_score + HOOK_BONUS), 3), hook_tokens, "hook"
        else:
            score, tokens, where = text_score, text_tokens, "transcript"
        results.append(Match(entry, score, where, tokens))

    results.sort(key=lambda m: (-m.score, -float(m.hook.get("confidence") or 0.0),
                                str(m.entry.get("id", ""))))
    return results[:limit] if limit else results
