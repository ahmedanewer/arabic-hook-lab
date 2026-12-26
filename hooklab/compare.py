"""Two hooks, side by side.

The point of comparing is to see why two hooks are different calls: the type,
the dialect, the confidence, and above all the words that fired for each. So
every side carries the hook evidence (pattern, weight, position) and the
dialect markers, not just the labels.
"""

from __future__ import annotations

import shutil
import unicodedata
from dataclasses import dataclass
from typing import Dict, List, Tuple

from .bank import Bank

CELL_WIDTH = 54
LABEL_WIDTH = 16


@dataclass
class Side:
    entry: Dict[str, object]

    @property
    def hook(self) -> Dict[str, object]:
        return self.entry.get("hook") or {}

    @property
    def dialect(self) -> Dict[str, object]:
        return self.entry.get("dialect") or {}

    @property
    def source(self) -> Dict[str, object]:
        return self.entry.get("source") or {}

    def evidence(self) -> List[Dict[str, object]]:
        items = self.hook.get("evidence") or []
        return [item for item in items if isinstance(item, dict)]

    def markers(self) -> List[str]:
        return [str(m) for m in (self.dialect.get("evidence") or [])]

    def evidence_text(self) -> str:
        return " · ".join(
            f"{item.get('pattern', '')} {item.get('weight', '')} @{item.get('position', '')}".strip()
            for item in self.evidence()
        )

    def as_dict(self) -> Dict[str, object]:
        return {
            "id": self.entry.get("id"),
            "hook": {
                "text": self.hook.get("text", ""),
                "type": self.hook.get("type", ""),
                "type_ar": self.hook.get("type_ar", ""),
                "confidence": self.hook.get("confidence", 0.0),
                "also": self.hook.get("also") or [],
                "evidence": self.evidence(),
            },
            "dialect": {
                "label": self.dialect.get("label", ""),
                "label_ar": self.dialect.get("label_ar", ""),
                "confidence": self.dialect.get("confidence", 0.0),
                "runner_up": self.dialect.get("runner_up"),
                "markers": self.markers(),
            },
            "language": self.entry.get("language", ""),
            "source": {"platform": self.source.get("platform", ""), "url": self.source.get("url", "")},
        }


def find(bank: Bank, reference: str) -> Side:
    """Look an entry up by its id, or by the start of it.

    Ids are ``hk-`` plus ten hex characters, so a prefix is what people type.
    An ambiguous or unknown prefix is an error that lists the candidates rather
    than a guess at the closest one.
    """
    reference = (reference or "").strip()
    if not reference:
        raise LookupError("no hook id given")
    for entry in bank.entries:
        if str(entry.get("id")) == reference:
            return Side(entry)
    matches = [e for e in bank.entries if str(e.get("id", "")).startswith(reference)]
    if len(matches) == 1:
        return Side(matches[0])
    if matches:
        ids = ", ".join(str(e.get("id")) for e in matches[:8])
        raise LookupError(f"'{reference}' matches {len(matches)} hooks: {ids}")
    raise LookupError(f"no hook with id '{reference}' in the bank ({len(bank.entries)} hooks)")


def compare(bank: Bank, left: str, right: str) -> Tuple[Side, Side]:
    return find(bank, left), find(bank, right)


def _width(text: str) -> int:
    """Display width: combining marks take no cell, CJK takes two."""
    total = 0
    for ch in text:
        if unicodedata.combining(ch) or unicodedata.category(ch) == "Mn":
            continue
        total += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return total


def _clip(text: str, width: int = CELL_WIDTH) -> str:
    """Squeeze one cell onto one line without cutting a word in half mid-cell."""
    text = " ".join(str(text).split())
    if _width(text) <= width:
        return text
    out: List[str] = []
    used = 0
    for ch in text:
        step = _width(ch)
        if used + step > width - 1:
            break
        out.append(ch)
        used += step
    return "".join(out).rstrip() + "…"


def _pad(text: str, width: int) -> str:
    return text + " " * max(0, width - _width(text))


def cell_width(columns: int = 0) -> int:
    """Fit both columns on the terminal, never below a readable 28 cells."""
    if not columns:
        columns = shutil.get_terminal_size((100, 24)).columns
    return max(28, min(CELL_WIDTH, (columns - LABEL_WIDTH - 4) // 2))


def rows(left: Side, right: Side) -> List[Tuple[str, str, str]]:
    def label(side: Side) -> str:
        hook_type = str(side.hook.get("type", ""))
        type_ar = str(side.hook.get("type_ar", ""))
        return f"{hook_type} ({type_ar})" if type_ar else hook_type

    def dialect(side: Side) -> str:
        name = str(side.dialect.get("label", ""))
        name_ar = str(side.dialect.get("label_ar", ""))
        return f"{name} ({name_ar})" if name_ar else name

    def source(side: Side) -> str:
        platform = str(side.source.get("platform", "")) or "?"
        url = str(side.source.get("url", ""))
        return f"{platform} · {url}" if url else platform

    return [
        ("hook", str(left.hook.get("text", "")), str(right.hook.get("text", ""))),
        ("type", label(left), label(right)),
        ("confidence", str(left.hook.get("confidence", 0.0)), str(right.hook.get("confidence", 0.0))),
        ("dialect", dialect(left), dialect(right)),
        ("dialect conf.", str(left.dialect.get("confidence", 0.0)), str(right.dialect.get("confidence", 0.0))),
        ("language", str(left.entry.get("language", "")), str(right.entry.get("language", ""))),
        ("hook evidence", left.evidence_text(), right.evidence_text()),
        ("dialect markers", " · ".join(left.markers()), " · ".join(right.markers())),
        ("source", source(left), source(right)),
    ]


def shared(left: Side, right: Side) -> List[str]:
    """Dialect markers both hooks carry, the quickest read on why they agree."""
    return [marker for marker in left.markers() if marker in set(right.markers())]


def render(left: Side, right: Side, columns: int = 0) -> str:
    """A two-column table, the ids as the column headings."""
    width = cell_width(columns)
    table = rows(left, right)
    label_width = max([len(name) for name, _l, _r in table] + [LABEL_WIDTH])
    lines = [f"  {'':<{label_width}}  {_pad(_clip(str(left.entry.get('id', '')), width), width)}  "
             f"{_clip(str(right.entry.get('id', '')), width)}"]
    for name, left_value, right_value in table:
        lines.append(f"  {name:<{label_width}}  {_pad(_clip(left_value, width), width)}  "
                     f"{_clip(right_value, width)}")
    common = shared(left, right)
    lines.append("")
    lines.append(f"  shared dialect markers: {' · '.join(common) if common else 'none'}")
    return "\n".join(lines)
