"""Speech to text.

The default engine is faster-whisper running locally: no API key, no upload,
and it handles Egyptian, Gulf and Levantine Arabic as well as English. The model
is downloaded once on first use (``small`` is the default, about 480 MB).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

DEFAULT_MODEL = "small"


@dataclass
class Word:
    start: float
    end: float
    text: str


@dataclass
class Transcript:
    text: str
    words: List[Word] = field(default_factory=list)
    language: str = ""
    language_probability: float = 0.0
    engine: str = "faster-whisper"
    model: str = ""

    def window(self, start: float = 0.0, end: float = 3.0) -> str:
        """Words whose start time falls inside ``[start, end)``."""
        picked = [w.text for w in self.words if start <= w.start < end]
        if picked:
            return " ".join(picked).strip()
        # Some clips have one long word object; fall back to the raw text.
        return self.text.strip() if start == 0.0 else ""

    def first_word_at(self) -> Optional[float]:
        return self.words[0].start if self.words else None

    def words_per_minute(self, until: float = 3.0) -> float:
        picked = [w for w in self.words if w.start < until]
        if not picked:
            return 0.0
        span = max(0.5, min(until, picked[-1].end) - max(0.0, picked[0].start))
        return round(len(picked) / span * 60.0, 1)

    def as_dict(self) -> Dict[str, object]:
        return {
            "text": self.text,
            "language": self.language,
            "language_probability": round(self.language_probability, 3),
            "engine": self.engine,
            "model": self.model,
            "word_count": len(self.words),
        }


def transcribe(audio_path: str, model_size: str = DEFAULT_MODEL, language: str = "auto",
               device: str = "auto", compute_type: str = "int8") -> Transcript:
    """Transcribe ``audio_path``; ``language`` is 'auto', 'ar' or 'en'."""
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:  # pragma: no cover - dependency error path
        raise RuntimeError(
            "faster-whisper is required for transcription: pip install faster-whisper"
        ) from exc

    lang = None if language in ("auto", "", None) else language
    model = WhisperModel(model_size, device=device, compute_type=compute_type)
    segments, info = model.transcribe(
        audio_path,
        language=lang,
        vad_filter=True,
        word_timestamps=True,
        beam_size=5,
    )

    words: List[Word] = []
    parts: List[str] = []
    for segment in segments:
        parts.append(segment.text.strip())
        for w in (segment.words or []):
            words.append(Word(start=float(w.start), end=float(w.end), text=w.word.strip()))

    return Transcript(
        text=" ".join(p for p in parts if p).strip(),
        words=words,
        language=getattr(info, "language", "") or (lang or ""),
        language_probability=float(getattr(info, "language_probability", 0.0) or 0.0),
        model=model_size,
    )


_TIMESTAMP = re.compile(
    r"(\d{2}):(\d{2}):(\d{2})[.,](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[.,](\d{3})"
)


def parse_vtt(path: str, language: str = "") -> Transcript:
    """Read a .vtt subtitle file (platform captions) into a Transcript."""
    lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    words: List[Word] = []
    text_parts: List[str] = []
    current: Optional[tuple] = None
    for line in lines:
        m = _TIMESTAMP.search(line)
        if m:
            start = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) + int(m.group(4)) / 1000
            end = int(m.group(5)) * 3600 + int(m.group(6)) * 60 + int(m.group(7)) + int(m.group(8)) / 1000
            current = (start, end)
            continue
        clean = re.sub(r"<[^>]+>", "", line).strip()
        if not clean or clean.startswith(("WEBVTT", "NOTE", "Kind:", "Language:")):
            continue
        if current:
            text_parts.append(clean)
            words.append(Word(start=current[0], end=current[1], text=clean))
            current = None
    return Transcript(
        text=" ".join(text_parts).strip(),
        words=words,
        language=language,
        language_probability=1.0,
        engine="subtitles",
        model="platform-captions",
    )
