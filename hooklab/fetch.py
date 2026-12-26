"""Getting a video onto disk from a URL or a local path."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional
from urllib.parse import urlparse

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)

PLATFORMS = {
    "instagram.com": "instagram",
    "tiktok.com": "tiktok",
    "youtube.com": "youtube",
    "youtu.be": "youtube",
    "facebook.com": "facebook",
    "fb.watch": "facebook",
    "twitter.com": "x",
    "x.com": "x",
    "snapchat.com": "snapchat",
    "linkedin.com": "linkedin",
    "pinterest.com": "pinterest",
}


@dataclass
class Video:
    path: str
    platform: str
    video_id: str
    url: str
    title: str = ""
    uploader: str = ""
    duration: float = 0.0
    subtitles: Optional[str] = None

    def as_dict(self) -> Dict[str, object]:
        return {
            "url": self.url,
            "platform": self.platform,
            "video_id": self.video_id,
            "title": self.title,
            "uploader": self.uploader,
            "duration_s": round(self.duration, 2),
        }


def platform_of(url: str) -> str:
    host = (urlparse(url).netloc or "").lower().lstrip("www.")
    for domain, name in PLATFORMS.items():
        if host.endswith(domain):
            return name
    return "direct" if url.startswith(("http://", "https://")) else "local"


def _video_id(url: str) -> str:
    patterns = [
        r"/reel/([A-Za-z0-9_-]+)", r"/reels/([A-Za-z0-9_-]+)",
        r"/shorts/([A-Za-z0-9_-]+)", r"/video/(\d+)",
        r"/status/(\d+)", r"[?&]v=([A-Za-z0-9_-]+)",
        r"/([A-Za-z0-9_-]{6,})/?$",
    ]
    for pattern in patterns:
        m = re.search(pattern, url)
        if m:
            return m.group(1)
    return ""


def fetch(url_or_path: str, workdir: str, prefer_subtitles: bool = False) -> Video:
    """Download ``url_or_path`` into ``workdir`` and return what we know about it."""
    Path(workdir).mkdir(parents=True, exist_ok=True)
    if os.path.exists(url_or_path):
        path = os.path.abspath(url_or_path)
        return Video(path=path, platform="local", video_id=Path(path).stem, url="",
                     title=Path(path).name)

    try:
        import yt_dlp  # imported here so the rest of the package works without it
    except ImportError as exc:  # pragma: no cover - dependency error path
        raise RuntimeError("yt-dlp is required to download URLs: pip install yt-dlp") from exc

    subs: Optional[str] = None
    outtmpl = os.path.join(workdir, "%(id)s.%(ext)s")
    opts = {
        "outtmpl": outtmpl,
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "noprogress": True,
        "http_headers": {"User-Agent": USER_AGENT},
        "format": "bv*[height<=1080]+ba/b[height<=1080]/b",
        "merge_output_format": "mp4",
    }
    if prefer_subtitles:
        opts.update({
            "writesubtitles": True, "writeautomaticsub": True,
            "subtitleslangs": ["ar", "ar-EG", "en", "en-US", "en-GB"],
            "subtitlesformat": "vtt",
        })

    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url_or_path, download=True)

    path = ydl.prepare_filename(info)
    if not os.path.exists(path):
        stem = os.path.splitext(path)[0]
        for ext in (".mp4", ".webm", ".mkv", ".mov"):
            if os.path.exists(stem + ext):
                path = stem + ext
                break

    if prefer_subtitles:
        requested = info.get("requested_subtitles") or {}
        for lang in ("ar", "ar-EG", "en", "en-US", "en-GB"):
            entry = requested.get(lang)
            if entry and entry.get("filepath") and os.path.exists(entry["filepath"]):
                subs = entry["filepath"]
                break

    return Video(
        path=path,
        platform=platform_of(url_or_path),
        video_id=str(info.get("id") or _video_id(url_or_path)),
        url=url_or_path,
        title=info.get("title") or "",
        uploader=info.get("uploader") or info.get("channel") or "",
        duration=float(info.get("duration") or 0.0),
        subtitles=subs,
    )
