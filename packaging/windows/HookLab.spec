# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller recipe for the one-file Windows build of the desktop app.

Run from the repository root:

    python -m PyInstaller packaging/windows/HookLab.spec --noconfirm

``build-bin/ffmpeg.exe`` and ``build-bin/ffprobe.exe`` are copied in by the
workflow before this runs; without them the app still starts and falls back to
whatever ffmpeg is on PATH.
"""

import os

from PyInstaller.utils.hooks import collect_all

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(SPEC))))

datas = [
    (os.path.join(ROOT, "data", "hook_patterns.json"), "data"),
    (os.path.join(ROOT, "data", "hook-bank.json"), "data"),
]

binaries = []
for name in ("ffmpeg.exe", "ffprobe.exe"):
    candidate = os.path.join(ROOT, "build-bin", name)
    if os.path.exists(candidate):
        binaries.append((candidate, "."))

hiddenimports = []
for package in ("faster_whisper", "ctranslate2", "tokenizers", "onnxruntime", "av", "huggingface_hub"):
    try:
        package_datas, package_binaries, package_hidden = collect_all(package)
    except Exception:
        continue
    datas += package_datas
    binaries += package_binaries
    hiddenimports += package_hidden

analysis = Analysis(
    [os.path.join(ROOT, "packaging", "windows", "launch_gui.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "matplotlib",
        "scipy",
        "pandas",
        "pytest",
        "PySide6.QtQml",
        "PySide6.QtQuick",
        "PySide6.Qt3DCore",
        "PySide6.QtWebEngineCore",
        "PySide6.QtMultimedia",
    ],
    noarchive=False,
)

pyz = PYZ(analysis.pure)

exe = EXE(
    pyz,
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    [],
    name="HookLab",
    debug=False,
    strip=False,
    upx=False,
    console=False,
    icon=os.path.join(ROOT, "packaging", "windows", "hooklab.ico"),
)
