"""Where HookLab keeps its files, run from source or frozen into one exe.

Running from a checkout, everything lives in the repo: the pattern tables and
the shared hook bank sit in ``data/``. A one-file build has no repo, so the
pattern tables ride inside the bundle and the bank becomes the user's own copy
in ``%LOCALAPPDATA%\\HookLab`` (or ``~/.local/share/hooklab`` elsewhere), seeded
from the bank that shipped with the build.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path


def frozen() -> bool:
    """True inside a PyInstaller build."""
    return bool(getattr(sys, "frozen", False))


def bundle_dir() -> Path:
    """The folder the app's own files are read from."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base)
    return Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    return bundle_dir() / "data"


def patterns_file() -> Path:
    return data_dir() / "hook_patterns.json"


def user_dir() -> Path:
    """A writable folder for the bank and the speech models."""
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    else:
        root = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
    path = root / "HookLab"
    path.mkdir(parents=True, exist_ok=True)
    return path


def bank_path() -> Path:
    """The bank the tool reads and grows."""
    override = os.environ.get("HOOKLAB_BANK")
    if override:
        return Path(override)
    if frozen():
        return user_dir() / "hook-bank.json"
    return data_dir() / "hook-bank.json"


def ensure_bank() -> Path:
    """Seed the user's bank from the one shipped with the build, once."""
    target = bank_path()
    if not target.exists():
        seed = data_dir() / "hook-bank.json"
        if seed.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(seed, target)
    return target


def model_dir() -> Path:
    """Where faster-whisper keeps downloaded models."""
    path = user_dir() / "models"
    path.mkdir(parents=True, exist_ok=True)
    return path


def tool_path(name: str) -> str:
    """Resolve ``ffmpeg``/``ffprobe``: bundled first, then PATH."""
    exe = name + (".exe" if os.name == "nt" else "")
    override = os.environ.get("HOOKLAB_FFMPEG")
    if override:
        candidate = Path(override)
        if candidate.is_dir():
            candidate = candidate / exe
        if candidate.exists():
            return str(candidate)
    folders = [bundle_dir()]
    if frozen():
        folders.append(Path(sys.executable).resolve().parent)
    for folder in folders:
        candidate = Path(folder) / exe
        if candidate.exists():
            return str(candidate)
    return shutil.which(name) or name
