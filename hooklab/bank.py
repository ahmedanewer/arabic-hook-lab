"""The hook bank: an append-only JSON file that works as a prompt library.

Every entry has a stable id derived from the hook text itself, so the same hook
pulled twice from two different reels lands once. Entries are never rewritten:
adding is append-only, and ``merge`` folds a contributed patch back in.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from .normalize import normalize

SCHEMA = 1
DEFAULT_BANK = Path(__file__).resolve().parent.parent / "data" / "hook-bank.json"


def fingerprint(text: str) -> str:
    return hashlib.sha256(normalize(text).encode("utf-8")).hexdigest()


def entry_id(text: str) -> str:
    return "hk-" + fingerprint(text)[:10]


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class Bank:
    def __init__(self, path: Optional[str] = None):
        self.path = Path(path) if path else DEFAULT_BANK
        self.entries: List[Dict[str, object]] = []
        self.load()

    def load(self) -> "Bank":
        if self.path.exists():
            with open(self.path, encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                self.entries = list(data.get("entries", []))
            else:
                self.entries = list(data)
        return self

    def save(self) -> None:
        payload = {
            "schema": SCHEMA,
            "name": "arabic-hook-lab hook bank",
            "updated_at": _now(),
            "count": len(self.entries),
            "entries": self.entries,
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(self.path.parent), suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
        os.replace(tmp, self.path)

    def has(self, text: str) -> bool:
        fp = fingerprint(text)
        return any(e.get("fingerprint") == fp for e in self.entries)

    def add(self, entry: Dict[str, object]) -> tuple[bool, str]:
        hook = entry.get("hook") or {}
        text = str(hook.get("text") or "").strip()
        if not text:
            return False, "empty hook text"
        fp = fingerprint(text)
        entry.setdefault("id", "hk-" + fp[:10])
        entry.setdefault("created_at", _now())
        entry["fingerprint"] = fp
        for existing in self.entries:
            if existing.get("fingerprint") == fp:
                return False, f"duplicate of {existing.get('id')}"
        self.entries.append(entry)
        return True, "added"

    def merge(self, other_entries: Iterable[Dict[str, object]]) -> Dict[str, int]:
        added = skipped = 0
        for entry in other_entries:
            ok, _reason = self.add(dict(entry))
            added += 1 if ok else 0
            skipped += 0 if ok else 1
        return {"added": added, "skipped": skipped, "total": len(self.entries)}

    def stats(self) -> Dict[str, object]:
        by_type: Dict[str, int] = {}
        by_dialect: Dict[str, int] = {}
        by_language: Dict[str, int] = {}
        for entry in self.entries:
            hook = entry.get("hook") or {}
            dialect = entry.get("dialect") or {}
            by_type[str(hook.get("type", "?"))] = by_type.get(str(hook.get("type", "?")), 0) + 1
            by_dialect[str(dialect.get("label", "?"))] = by_dialect.get(str(dialect.get("label", "?")), 0) + 1
            lang = str(entry.get("language", "?"))
            by_language[lang] = by_language.get(lang, 0) + 1
        return {
            "count": len(self.entries),
            "by_type": dict(sorted(by_type.items(), key=lambda kv: -kv[1])),
            "by_dialect": dict(sorted(by_dialect.items(), key=lambda kv: -kv[1])),
            "by_language": dict(sorted(by_language.items(), key=lambda kv: -kv[1])),
            "path": str(self.path),
        }

    def recent(self, limit: int = 5) -> List[Dict[str, object]]:
        """The newest entries first.

        ``created_at`` is written by this package in UTC, so a plain string
        sort is a time sort; the file position breaks a tie between two hooks
        saved in the same second.
        """
        ordered = sorted(
            enumerate(self.entries),
            key=lambda pair: (str(pair[1].get("created_at", "")), pair[0]),
            reverse=True,
        )
        return [entry for _index, entry in ordered[:limit]]

    def export_prompts(self, limit: int = 0, dialect: Optional[str] = None,
                       language: Optional[str] = None) -> str:
        """Markdown blocks ready to paste into any model as a prompt library."""
        selected = [
            e for e in self.entries
            if (not dialect or (e.get("dialect") or {}).get("label") == dialect)
            and (not language or e.get("language") == language)
        ]
        if limit:
            selected = selected[:limit]
        groups: Dict[tuple, List[Dict[str, object]]] = {}
        for entry in selected:
            key = (
                entry.get("language", "?"),
                (entry.get("dialect") or {}).get("label", "?"),
                (entry.get("hook") or {}).get("type", "?"),
            )
            groups.setdefault(key, []).append(entry)

        out: List[str] = []
        for (lang, dial, hook_type), items in sorted(groups.items()):
            out.append(f"### {lang} / {dial} / {hook_type}  ({len(items)})")
            for entry in items:
                hook = entry.get("hook") or {}
                text = str(hook.get("text", "")).strip()
                source = (entry.get("source") or {}).get("platform", "")
                out.append(f'- "{text}"' + (f"  ({source})" if source else ""))
            out.append("")
        return "\n".join(out).strip() + "\n"
