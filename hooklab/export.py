"""Exporting the bank for sharing and analysis.

``hooklab bank export`` already turns the bank into a prompt library for a
model. This module is the other half: a flat CSV for a spreadsheet or a
notebook, and a Markdown table for a README, a doc or a chat message. Both
carry the same columns, so a row in one can be found in the other.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence

from .bank import Bank

COLUMNS = [
    "id",
    "hook_text",
    "hook_type",
    "hook_type_ar",
    "hook_confidence",
    "dialect",
    "dialect_ar",
    "dialect_confidence",
    "language",
    "platform",
    "url",
    "created_at",
    "evidence",
    "dialect_evidence",
]

FORMATS = ("csv", "md")


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _evidence(entry: Dict[str, object]) -> str:
    items = (entry.get("hook") or {}).get("evidence") or []
    return "; ".join(
        f"{item.get('pattern', '')} {item.get('weight', '')} @{item.get('position', '')}".strip()
        for item in items
        if isinstance(item, dict)
    )


def _dialect_evidence(entry: Dict[str, object]) -> str:
    markers = (entry.get("dialect") or {}).get("evidence") or []
    return "; ".join(str(m) for m in markers)


def row(entry: Dict[str, object]) -> Dict[str, object]:
    """One flat record, the same shape in CSV and in Markdown."""
    hook = entry.get("hook") or {}
    dialect = entry.get("dialect") or {}
    source = entry.get("source") or {}
    return {
        "id": entry.get("id", ""),
        "hook_text": hook.get("text", ""),
        "hook_type": hook.get("type", ""),
        "hook_type_ar": hook.get("type_ar", ""),
        "hook_confidence": hook.get("confidence", ""),
        "dialect": dialect.get("label", ""),
        "dialect_ar": dialect.get("label_ar", ""),
        "dialect_confidence": dialect.get("confidence", ""),
        "language": entry.get("language", ""),
        "platform": source.get("platform", ""),
        "url": source.get("url", ""),
        "created_at": entry.get("created_at", ""),
        "evidence": _evidence(entry),
        "dialect_evidence": _dialect_evidence(entry),
    }


def select(entries: Iterable[Dict[str, object]], dialect: Optional[str] = None,
           language: Optional[str] = None, limit: int = 0) -> List[Dict[str, object]]:
    chosen = [
        e for e in entries
        if (not dialect or (e.get("dialect") or {}).get("label") == dialect)
        and (not language or e.get("language") == language)
    ]
    return chosen[:limit] if limit else chosen


def to_csv(entries: Sequence[Dict[str, object]]) -> str:
    """The whole bank as CSV, UTF-8, one header row."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    for entry in entries:
        writer.writerow(row(entry))
    return buffer.getvalue()


def _cell(value: object) -> str:
    """Markdown cells cannot carry a raw pipe or a newline."""
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def to_markdown(entries: Sequence[Dict[str, object]], bank: Optional[Bank] = None) -> str:
    """The bank as one Markdown table with a small summary on top."""
    counts = bank.stats() if bank is not None else {}
    total = counts.get("count", len(entries))
    by_type = counts.get("by_type") or _count(entries, lambda e: (e.get("hook") or {}).get("type"))
    by_dialect = counts.get("by_dialect") or _count(entries, lambda e: (e.get("dialect") or {}).get("label"))
    by_language = counts.get("by_language") or _count(entries, lambda e: e.get("language"))

    lines = [
        "# arabic-hook-lab · hook bank",
        "",
        f"- exported: {_now()}",
        f"- hooks: {total}" + (f" (this export: {len(entries)})" if len(entries) != total else ""),
        f"- types: {_pairs(by_type)}",
        f"- dialects: {_pairs(by_dialect)}",
        f"- languages: {_pairs(by_language)}",
        "",
        "| ID | Hook | Type | Dialect | Hook conf. | Dialect conf. | Language | Source |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for entry in entries:
        data = row(entry)
        source = data["platform"] or ""
        if data["url"]:
            source = f"[{source or 'link'}]({data['url']})"
        lines.append("| " + " | ".join([
            _cell(data["id"]),
            _cell(data["hook_text"]),
            _cell(f"{data['hook_type']} ({data['hook_type_ar']})" if data["hook_type_ar"] else data["hook_type"]),
            _cell(f"{data['dialect']} ({data['dialect_ar']})" if data["dialect_ar"] else data["dialect"]),
            _cell(data["hook_confidence"]),
            _cell(data["dialect_confidence"]),
            _cell(data["language"]),
            _cell(source),
        ]) + " |")
    lines.append("")
    return "\n".join(lines)


def _count(entries: Sequence[Dict[str, object]], key) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for entry in entries:
        value = str(key(entry) or "?")
        out[value] = out.get(value, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))


def _pairs(counts: Dict[str, int]) -> str:
    return " · ".join(f"{name} {count}" for name, count in counts.items()) or "none"


def write(
    bank: Bank,
    out_dir: str = "out",
    formats: Sequence[str] = FORMATS,
    dialect: Optional[str] = None,
    language: Optional[str] = None,
    limit: int = 0,
) -> Dict[str, str]:
    """Write the export files and return ``{format: path}``."""
    unknown = [f for f in formats if f not in FORMATS]
    if unknown:
        raise ValueError(f"unknown export format: {', '.join(unknown)} (use csv, md)")
    entries = select(bank.entries, dialect=dialect, language=language, limit=limit)
    folder = Path(out_dir)
    folder.mkdir(parents=True, exist_ok=True)

    written: Dict[str, str] = {}
    if "csv" in formats:
        path = folder / "hook-bank.csv"
        path.write_text(to_csv(entries), encoding="utf-8")
        written["csv"] = str(path)
    if "md" in formats:
        path = folder / "hook-bank.md"
        path.write_text(to_markdown(entries, bank), encoding="utf-8")
        written["md"] = str(path)
    return written
