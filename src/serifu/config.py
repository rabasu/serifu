"""Shared paths and per-project settings."""
from __future__ import annotations

import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
VIDEO_DIR = DATA / "video"
FRAME_DIR = DATA / "frames"
ROI_DIR = DATA / "roi"
OCR_DIR = DATA / "ocr"
PREVIEW_DIR = DATA / "preview"

# 作品 / 対象キャラ
TITLE = "マギアレコード"
TARGET_CHARACTER = "里見灯花"

# 対象動画は videos.txt に1行1URLで書く（# 以降はコメント）。
# 動画を足すときはこのファイルに追記してパイプラインを回すだけでよい。
VIDEO_LIST = ROOT / "videos.txt"


def videos() -> list[str]:
    if not VIDEO_LIST.exists():
        return []
    out = []
    for line in VIDEO_LIST.read_text(encoding="utf-8").splitlines():
        url = line.split("#", 1)[0].strip()
        if url:
            out.append(url)
    return out

# フレーム抽出レート
FPS = 2.5


def ffmpeg() -> str:
    """winget 版 ffmpeg は PATH 反映がシェル再起動待ちになることがあるので自前で探す。"""
    found = shutil.which("ffmpeg")
    if found:
        return found
    for base in (
        os.environ.get("LOCALAPPDATA", ""),
        os.environ.get("ProgramFiles", ""),
    ):
        if not base:
            continue
        for cand in Path(base).glob("**/ffmpeg.exe"):
            return str(cand)
    raise FileNotFoundError("ffmpeg not found")


def ensure_dirs() -> None:
    for d in (VIDEO_DIR, FRAME_DIR, ROI_DIR, OCR_DIR, PREVIEW_DIR):
        d.mkdir(parents=True, exist_ok=True)
