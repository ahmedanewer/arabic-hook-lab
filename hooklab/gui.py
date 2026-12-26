"""The desktop app, minus the widgets.

Everything here is plain Python: the words the window shows, the choices it
offers, the checks it runs before the first analysis, and the ``--selftest``
the Windows build runs on itself. The Qt window lives in
:mod:`hooklab.gui_qt` and is imported only when the app actually starts, so the
package, the tests and CI keep working with no Qt installed.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from . import __version__
from . import paths
from .report import DIALECT_NAMES_AR, TYPE_NAMES_AR
from .transcribe import DEFAULT_MODEL

APP_NAME = "HookLab"

# model size -> (label, approximate download in MB)
MODEL_CHOICES = [
    ("tiny", "سريع جدًا · أقل دقة", 75),
    ("base", "سريع", 145),
    ("small", "متوازن (المقترح)", 484),
    ("medium", "أدق · أبطأ", 1500),
]

LANGUAGE_CHOICES = [
    ("auto", "تلقائي"),
    ("ar", "عربي"),
    ("en", "إنجليزي"),
]


def human_size(megabytes: int) -> str:
    if megabytes >= 1000:
        text = f"{megabytes / 1000:.1f}"
        return text.replace(".0", "") + " جيجا"
    return f"{megabytes} ميجا"


def model_label(size: str) -> str:
    for name, label, download in MODEL_CHOICES:
        if name == size:
            return f"{label} · {human_size(download)}"
    return size


def model_download_mb(size: str) -> int:
    for name, _label, download in MODEL_CHOICES:
        if name == size:
            return download
    return 0


def source_kind(text: str) -> str:
    """``url``, ``file``, ``empty`` or ``missing`` for whatever is in the box."""
    text = (text or "").strip().strip('"').strip("'")
    if not text:
        return "empty"
    if text.startswith(("http://", "https://")):
        return "url"
    if os.path.exists(text):
        return "file"
    return "missing"


def source_problem(kind: str) -> str:
    if kind == "empty":
        return "الصق لينك أو اختار ملف الأول"
    if kind == "missing":
        return "المسار ده مش موجود · اختار الملف من الزرار جنبه"
    return ""


def summary(entry: Dict[str, object]) -> Dict[str, object]:
    """The few facts the result card shows, in the words the window uses."""
    hook = entry.get("hook") or {}
    dialect = entry.get("dialect") or {}
    hook_type = str(hook.get("type") or "")
    dialect_label = str(dialect.get("label") or "")
    return {
        "id": str(entry.get("id") or ""),
        "type": hook_type,
        "type_ar": TYPE_NAMES_AR.get(hook_type, hook_type),
        "dialect": dialect_label,
        "dialect_ar": DIALECT_NAMES_AR.get(dialect_label, dialect_label),
        "hook_confidence": float(hook.get("confidence") or 0.0),
        "dialect_confidence": float(dialect.get("confidence") or 0.0),
        "hook_text": str(hook.get("text") or ""),
        "language": str(entry.get("language") or ""),
        "also": [str(item) for item in (hook.get("also") or [])],
        "evidence": [str(item.get("pattern", "")) for item in (hook.get("evidence") or [])
                     if item.get("pattern")],
        "dialect_evidence": [str(item) for item in (dialect.get("evidence") or [])],
    }


def percent(value: float) -> str:
    return f"{round(value * 100)}%"


def headline(entry: Dict[str, object]) -> str:
    facts = summary(entry)
    return f"{facts['type_ar']} · {facts['dialect_ar']}"


def score_line(entry: Dict[str, object]) -> str:
    facts = summary(entry)
    return (f"ثقة النوع {percent(facts['hook_confidence'])} · "
            f"ثقة اللهجة {percent(facts['dialect_confidence'])}")


def evidence_line(entry: Dict[str, object]) -> str:
    facts = summary(entry)
    hook_words = "، ".join(facts["evidence"][:6]) or "مفيش"
    dialect_words = "، ".join(facts["dialect_evidence"][:6]) or "مفيش"
    return f"أدلة النوع: {hook_words}   ·   علامات اللهجة: {dialect_words}"


def detail_lines(entry: Dict[str, object]) -> List[str]:
    """The short Arabic block under the result card."""
    facts = summary(entry)
    source = entry.get("source") or {}
    media = entry.get("media") or {}
    lines = [
        f"الهوك: {facts['hook_text']}",
        f"المنصة: {source.get('platform') or 'ملف محلي'} · المدة: {media.get('duration_s', '')} ثانية",
        f"اللغة: {facts['language']} · رقم الهوك: {facts['id']}",
    ]
    if facts["also"]:
        lines.append("إشارات تانية: " + "، ".join(facts["also"]))
    return lines


def bank_line(count: int) -> str:
    return f"البنك: {count} هوك"


def bank_stats_text(stats: Dict[str, object]) -> str:
    """The bank summary the window shows, in Arabic."""
    def counts(values) -> str:
        return ", ".join(f"{name} {count}" for name, count in (values or {}).items()) or "—"
    return "\n".join([
        f"عدد الهوكات: {stats.get('count', 0)}",
        "الأنواع: " + counts(stats.get("by_type")),
        "اللهجات: " + counts(stats.get("by_dialect")),
        "اللغات: " + counts(stats.get("by_language")),
    ])


def model_cache_root() -> Path:
    home = os.environ.get("HF_HOME")
    if home:
        return Path(home) / "hub"
    return Path.home() / ".cache" / "huggingface" / "hub"


def model_cached(size: str) -> bool:
    """Best-effort: has this whisper model already been downloaded once?"""
    root = model_cache_root()
    if not root.exists():
        return False
    needle = f"faster-whisper-{size}".lower()
    try:
        for folder in root.iterdir():
            if needle in folder.name.lower():
                return True
    except OSError:
        return False
    return False


def first_run_note(size: str) -> str:
    if model_cached(size):
        return ""
    return (f"أول تحليل بيحمّل موديل {size} مرة واحدة بس "
            f"(حوالي {human_size(model_download_mb(size))}) وبعدها بيشتغل أوفلاين.")


def _checks() -> List[tuple]:
    """(name, value, required) — a frozen build must have every required one."""
    checks = [
        ("version", __version__, False),
        ("patterns file", str(paths.patterns_file()), False),
        ("patterns exist", paths.patterns_file().exists(), True),
        ("bank file", str(paths.bank_path()), False),
    ]
    try:
        from .lexicon import book  # noqa: F401
        checks.append(("pattern tables load", True, True))
    except Exception as exc:  # pragma: no cover - only when the bundle is broken
        checks.append(("pattern tables load", f"failed: {exc}", True))
    try:
        from .bank import Bank
        checks.append(("bank loads", len(Bank().entries), True))
    except Exception as exc:  # pragma: no cover
        checks.append(("bank loads", f"failed: {exc}", True))
    checks.append(("ffmpeg", paths.tool_path("ffmpeg"), paths.frozen()))
    try:
        import PySide6  # noqa: F401
        checks.append(("PySide6", PySide6.__version__, paths.frozen()))
    except Exception as exc:  # pragma: no cover
        checks.append(("PySide6", f"failed: {exc}", paths.frozen()))
    return checks


def _broken(value: object) -> bool:
    return value is False or (isinstance(value, str) and value.startswith("failed"))


def selftest() -> int:
    """Prove a frozen build can start: resources, tables, bank, ffmpeg, Qt."""
    checks = _checks()
    lines = [f"{name}: {value}" for name, value, _required in checks]
    ok = all(not (required and _broken(value)) for _name, value, required in checks)
    report = "\n".join(lines) + f"\nresult: {'ok' if ok else 'failed'}\n"
    log = os.environ.get("HOOKLAB_SELFTEST_LOG")
    if log:
        Path(log).write_text(report, encoding="utf-8")
    try:
        sys.stdout.write(report)
        sys.stdout.flush()
    except Exception:  # pragma: no cover - the windowed build has no console
        pass
    return 0 if ok else 1


def launch(argv: Optional[Sequence[str]] = None) -> int:
    """Start the window (or run the self-test a build passes ``--selftest`` for)."""
    args = list(sys.argv[1:] if argv is None else argv)
    os.environ.setdefault("HF_HOME", str(paths.model_dir()))
    paths.ensure_bank()
    if "--selftest" in args:
        return selftest()
    try:
        from . import gui_qt
    except ImportError as exc:
        sys.stderr.write(
            'the desktop app needs PySide6: pip install "arabic-hook-lab[gui]"\n'
            f"({exc})\n"
        )
        return 2
    return gui_qt.main([APP_NAME, *args])
