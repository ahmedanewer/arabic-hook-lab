"""Human-readable report for one analyzed video."""

from __future__ import annotations

import os
from typing import Dict, Optional

TYPE_NAMES_AR = {
    "question": "سؤال",
    "number": "رقم",
    "comparison": "مقارنة",
    "loss_framing": "خوف من الخسارة",
    "objection": "اعتراض",
    "pattern_interrupt": "قطع النمط",
    "statement": "خبر",
}

DIALECT_NAMES_AR = {
    "egyptian": "مصري",
    "gulf": "خليجي",
    "levantine": "شامي",
    "iraqi": "عراقي",
    "maghrebi": "مغربي",
    "msa": "فصحى",
    "english": "إنجليزي",
    "unclear": "غير محدد",
}


def _bar(value: float, width: int = 10) -> str:
    filled = max(0, min(width, round(value * width)))
    return "█" * filled + "·" * (width - filled)


def render_markdown(entry: Dict[str, object], sheet_path: Optional[str] = None) -> str:
    hook = entry.get("hook") or {}
    dialect = entry.get("dialect") or {}
    source = entry.get("source") or {}
    media = entry.get("media") or {}
    delivery = entry.get("delivery") or {}
    visual = entry.get("visual") or {}

    hook_type = str(hook.get("type", ""))
    dialect_label = str(dialect.get("label", ""))
    lines = [
        f"# {entry.get('id', '')} · {TYPE_NAMES_AR.get(hook_type, hook_type)} / {DIALECT_NAMES_AR.get(dialect_label, dialect_label)}",
        "",
        f"> {hook.get('text', '')}",
        "",
        "## الهوك",
        "",
        f"- النوع: **{TYPE_NAMES_AR.get(hook_type, hook_type)}** (`{hook_type}`) بثقة {hook.get('confidence', 0)}",
        f"- معاه إشارات: {', '.join(hook.get('also') or []) or 'مفيش'}",
        f"- كلمات الدليل: {', '.join(e.get('pattern', '') for e in (hook.get('evidence') or [])) or 'مفيش'}",
        "",
        "## اللهجة",
        "",
        f"- {DIALECT_NAMES_AR.get(dialect_label, dialect_label)} بثقة {dialect.get('confidence', 0)}"
        + (f" (قريب منها: {dialect.get('runner_up')})" if dialect.get("runner_up") else ""),
        f"- علامات: {', '.join(dialect.get('evidence') or []) or 'مفيش'}",
        "",
        "## الإلقاء والصور",
        "",
        f"- أول كلمة عند: {delivery.get('first_word_s')} ثانية",
        f"- سرعة الكلام في أول 3 ثواني: {delivery.get('words_per_minute')} كلمة/دقيقة",
        f"- كلام في أول ثانية: {'أيوه' if delivery.get('speech_in_first_second') else 'لأ'}",
        f"- قطع في أول 3 ثواني: {visual.get('cuts_in_hook')}",
        f"- إضاءة: {visual.get('brightness')} · حركة: {visual.get('motion')}",
        "",
        "## الفيديو",
        "",
        f"- المنصة: {source.get('platform', '')} · المدة: {media.get('duration_s', '')} ثانية · {media.get('width', '')}×{media.get('height', '')}",
        f"- اللغة: {entry.get('language', '')} · المحرك: {entry.get('engine', '')} ({entry.get('model', '')})",
        f"- الرابط: {source.get('url', '') or 'ملف محلي'}",
        "",
        "## النص الكامل",
        "",
        str(entry.get("transcript", "")).strip() or "_مفيش كلام مسموع_",
        "",
    ]
    if sheet_path and os.path.exists(sheet_path):
        lines += ["## أول 3 ثواني", "", f"![contact sheet]({sheet_path})", ""]
    return "\n".join(lines)
