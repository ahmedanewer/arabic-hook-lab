"""Video and audio handling built on ffmpeg.

Everything here shells out to ``ffmpeg``/``ffprobe``: no extra Python media
dependency, and the same commands work on a laptop, a server or CI.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from .paths import tool_path


class MediaError(RuntimeError):
    pass


def _require(tool: str) -> str:
    """ffmpeg/ffprobe: the copy shipped with the app first, then PATH."""
    path = tool_path(tool)
    if os.path.isabs(path) and os.path.exists(path):
        return path
    found = shutil.which(tool)
    if not found:
        raise MediaError(f"{tool} is not installed or not on PATH")
    return found


def run(cmd: List[str]) -> str:
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if proc.returncode != 0:
        tail = proc.stderr.decode("utf-8", "replace").strip().splitlines()[-3:]
        raise MediaError(" ".join(cmd[:3]) + " failed: " + " | ".join(tail))
    return proc.stdout.decode("utf-8", "replace")


@dataclass
class Probe:
    duration: float
    width: int
    height: int
    fps: float
    has_audio: bool
    has_video: bool
    codec: str = ""

    def as_dict(self) -> Dict[str, object]:
        return {
            "duration_s": round(self.duration, 2),
            "width": self.width,
            "height": self.height,
            "fps": round(self.fps, 2),
            "has_audio": self.has_audio,
            "has_video": self.has_video,
            "codec": self.codec,
        }


def probe(path: str) -> Probe:
    out = run([
        _require("ffprobe"), "-v", "error", "-print_format", "json",
        "-show_format", "-show_streams", path,
    ])
    data = json.loads(out or "{}")
    streams = data.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    duration = float(data.get("format", {}).get("duration") or 0.0)
    fps = 0.0
    if video:
        rate = video.get("avg_frame_rate") or "0/1"
        try:
            num, den = rate.split("/")
            fps = float(num) / float(den) if float(den) else 0.0
        except (ValueError, ZeroDivisionError):
            fps = 0.0
    return Probe(
        duration=duration,
        width=int(video.get("width", 0)) if video else 0,
        height=int(video.get("height", 0)) if video else 0,
        fps=fps,
        has_audio=audio is not None,
        has_video=video is not None,
        codec=(video or {}).get("codec_name", ""),
    )


def extract_audio(video: str, out_wav: str, start: Optional[float] = None,
                  duration: Optional[float] = None, sample_rate: int = 16000) -> str:
    """Mono 16 kHz wav, the format every speech model wants."""
    cmd = [_require("ffmpeg"), "-y", "-v", "error"]
    if start is not None:
        cmd += ["-ss", f"{start:.3f}"]
    cmd += ["-i", video]
    if duration is not None:
        cmd += ["-t", f"{duration:.3f}"]
    cmd += ["-vn", "-ac", "1", "-ar", str(sample_rate), "-f", "wav", out_wav]
    run(cmd)
    return out_wav


def extract_frames(video: str, out_dir: str, window: float = 3.0, fps: float = 3.0,
                   width: int = 360) -> Dict[str, object]:
    """Pull frames from the first ``window`` seconds and build a contact sheet."""
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    pattern = os.path.join(out_dir, "frame_%02d.jpg")
    run([
        _require("ffmpeg"), "-y", "-v", "error", "-t", f"{window:.3f}", "-i", video,
        "-vf", f"fps={fps},scale={width}:-2", "-q:v", "3", pattern,
    ])
    frames = sorted(str(p) for p in Path(out_dir).glob("frame_*.jpg"))
    sheet = os.path.join(out_dir, "sheet.jpg")
    columns = 3
    run([
        _require("ffmpeg"), "-y", "-v", "error", "-t", f"{window:.3f}", "-i", video,
        "-vf", f"fps={fps},scale={width}:-2,tile={columns}x{max(1, (len(frames) + columns - 1) // columns)}",
        "-frames:v", "1", sheet,
    ])
    return {"frames": frames, "sheet": sheet if os.path.exists(sheet) else None,
            "window_s": window, "fps": fps}


def brightness(video: str, window: float = 3.0) -> float:
    """Mean luma of the first seconds, 0 (black) to 1 (white)."""
    try:
        out = run([
            _require("ffmpeg"), "-v", "error", "-t", f"{window:.3f}", "-i", video,
            "-vf", "signalstats,metadata=print:file=-", "-f", "null", "-",
        ])
    except MediaError:
        return 0.0
    values = [float(line.split("=")[1]) for line in out.splitlines()
              if "lavfi.signalstats.YAVG" in line]
    if not values:
        return 0.0
    return round(sum(values) / len(values) / 255.0, 3)


def motion(video: str, window: float = 3.0, fps: float = 2.0) -> float:
    """Mean frame-to-frame change in the first seconds, a rough cut/motion signal."""
    tmp = Path(os.environ.get("TMPDIR", "/tmp")) / "hooklab_motion"
    if tmp.exists():
        shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        run([
            _require("ffmpeg"), "-y", "-v", "error", "-t", f"{window:.3f}", "-i", video,
            "-vf", f"fps={fps},scale=64:36", "-pix_fmt", "gray", os.path.join(str(tmp), "m_%02d.pgm"),
        ])
        frames = sorted(tmp.glob("m_*.pgm"))
        if len(frames) < 2:
            return 0.0
        diffs = []
        prev = _read_pgm(frames[0])
        for f in frames[1:]:
            cur = _read_pgm(f)
            if not prev or not cur or len(prev) != len(cur):
                prev = cur
                continue
            diffs.append(sum(abs(a - b) for a, b in zip(prev, cur)) / len(cur) / 255.0)
            prev = cur
        return round(sum(diffs) / len(diffs), 3) if diffs else 0.0
    except MediaError:
        return 0.0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _read_pgm(path: Path) -> Optional[List[int]]:
    data = path.read_bytes()
    # P5 header: magic, width height, maxval, then raw bytes.
    parts = data.split(b"\n", 3)
    if len(parts) < 4 or not parts[0].startswith(b"P5"):
        return None
    return list(parts[3])


def scene_cuts(video: str, window: float = 3.0, threshold: float = 0.3) -> int:
    """How many hard cuts land inside the hook window."""
    try:
        out = run([
            _require("ffmpeg"), "-v", "error", "-t", f"{window:.3f}", "-i", video,
            "-vf", f"select='gt(scene,{threshold})',metadata=print:file=-", "-f", "null", "-",
        ])
    except MediaError:
        return 0
    return sum(1 for line in out.splitlines() if "pts_time" in line)
