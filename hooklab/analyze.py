"""The pipeline: video in, hook record out."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, Optional

from . import dialect as dialect_mod
from . import hooks as hooks_mod
from . import language as language_mod
from .bank import Bank
from .fetch import Video, fetch
from .media import brightness, extract_audio, extract_frames, motion, probe, scene_cuts
from .report import render_markdown
from .transcribe import Transcript, parse_vtt, transcribe

HOOK_WINDOW_S = 3.0
CONTEXT_WINDOW_S = 6.0


@dataclass
class AnalysisResult:
    video: Video
    transcript: Transcript
    language: str
    hook: hooks_mod.HookResult
    dialect: dialect_mod.DialectResult
    entry: Dict[str, object]
    report_path: str
    json_path: str
    frames_dir: str
    added_to_bank: bool
    bank_reason: str


def analyze(
    source: str,
    out_dir: str = "out",
    work_dir: Optional[str] = None,
    bank: Optional[Bank] = None,
    model: str = "small",
    language: str = "auto",
    prefer_subtitles: bool = False,
    keep_frames: bool = True,
    save_to_bank: bool = True,
    progress: Optional[Callable[[str], None]] = None,
) -> AnalysisResult:
    def step(message: str) -> None:
        if progress:
            progress(message)

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    work = Path(work_dir or out_path / "_work")
    work.mkdir(parents=True, exist_ok=True)

    step(f"fetching video: {source}")
    video = fetch(source, str(work), prefer_subtitles=prefer_subtitles)
    info = probe(video.path)
    step(f"video ready: {video.platform} {video.video_id} · {info.duration:.1f}s · {info.width}x{info.height}")

    if not info.has_audio:
        raise RuntimeError("this video has no audio track, so there is no spoken hook to classify")

    step("extracting audio (16 kHz mono)")
    audio_path = str(work / "audio.wav")
    extract_audio(video.path, audio_path)

    transcript: Optional[Transcript] = None
    if prefer_subtitles and video.subtitles:
        transcript = parse_vtt(video.subtitles)
        if len(transcript.text) < 8:
            transcript = None
    if transcript is None:
        step(f"transcribing with whisper-{model} (language: {language})")
        transcript = transcribe(audio_path, model_size=model, language=language)
    step(f"transcript ready: {len(transcript.words)} words, language {transcript.language}")

    if len(transcript.text.strip()) < 3:
        raise RuntimeError("no speech detected in this video; there is no spoken hook to classify")

    spoken = language_mod.detect(transcript.text)
    lang = spoken.code if spoken.code != "und" else (transcript.language or "und")
    if language in ("ar", "en"):
        lang = language

    hook_text = transcript.window(0.0, HOOK_WINDOW_S)
    context_text = transcript.window(HOOK_WINDOW_S, CONTEXT_WINDOW_S)
    step(f"hook window (0-3s): {hook_text[:120]}")
    hook = hooks_mod.classify(hook_text, context_text)
    dialect = dialect_mod.classify(transcript.text, language=lang)
    step(f"classified: {hook.label} ({hook.confidence}) · dialect {dialect.label} ({dialect.confidence})")

    frames_dir = str(Path(out_dir) / "frames" / (video.video_id or "clip"))
    step("pulling the first 3 seconds of frames")
    frame_info = extract_frames(video.path, frames_dir, window=HOOK_WINDOW_S)
    visual = {
        "brightness": brightness(video.path, HOOK_WINDOW_S),
        "motion": motion(video.path, HOOK_WINDOW_S),
        "cuts_in_hook": scene_cuts(video.path, HOOK_WINDOW_S),
        "contact_sheet": frame_info.get("sheet"),
        "frame_count": len(frame_info.get("frames", [])),
    }

    entry: Dict[str, object] = {
        "schema": 1,
        "created_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "language": lang,
        "source": video.as_dict(),
        "media": info.as_dict(),
        "hook": {
            "text": hook_text or transcript.text[:160],
            "window_s": HOOK_WINDOW_S,
            "type": hook.label,
            "type_ar": hook.label_ar,
            "confidence": hook.confidence,
            "also": hook.also,
            "scores": {k: round(v, 3) for k, v in sorted(hook.scores.items(), key=lambda kv: -kv[1])},
            "evidence": [h.as_dict() for hits in hook.evidence.values() for h in hits][:8],
        },
        "dialect": {
            "label": dialect.label,
            "label_ar": dialect.label_ar,
            "confidence": dialect.confidence,
            "runner_up": dialect.runner_up,
            "mixed": dialect.mixed,
            "evidence": [p for markers in dialect.evidence.values() for p in markers][:8],
        },
        "delivery": {
            "first_word_s": transcript.first_word_at(),
            "words_per_minute": transcript.words_per_minute(HOOK_WINDOW_S),
            "speech_in_first_second": bool(transcript.window(0.0, 1.0)),
            "language_probability": round(transcript.language_probability, 3),
        },
        "visual": visual,
        "transcript": transcript.text,
        "engine": transcript.engine,
        "model": transcript.model,
        "tags": [],
        "notes": "",
    }

    from .bank import entry_id
    entry["id"] = entry_id(str(entry["hook"]["text"]))

    step(f"bank entry {entry['id']} ready")
    added, reason = (False, "bank disabled")
    if save_to_bank:
        target = bank or Bank()
        added, reason = target.add(entry)
        if added:
            target.save()

    json_path = str(out_path / f"{entry['id']}.json")
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(entry, fh, ensure_ascii=False, indent=1)
        fh.write("\n")

    report_path = str(out_path / f"{entry['id']}.md")
    with open(report_path, "w", encoding="utf-8") as fh:
        fh.write(render_markdown(entry, sheet_path=visual.get("contact_sheet")))

    return AnalysisResult(video, transcript, lang, hook, dialect, entry, report_path,
                          json_path, frames_dir, added, reason)
