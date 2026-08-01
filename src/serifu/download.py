"""Step 1: yt-dlp で動画を最高画質DL（音声は OCR に不要なので映像のみ）。

    python -m serifu.download            # videos.txt の全件（済みは飛ばす）
    python -m serifu.download <url> ...  # URL を直接指定
"""
from __future__ import annotations

import subprocess
import sys

from serifu import config


def download(url: str) -> None:
    cmd = [
        sys.executable, "-m", "yt_dlp",
        # YouTube はJSランタイム無しだと高解像度フォーマットが落ちる
        "--js-runtimes", "node",
        "-f", "bv*[ext=mp4]/bv*",
        "--ffmpeg-location", config.ffmpeg(),
        "-o", str(config.VIDEO_DIR / "%(id)s.%(ext)s"),
        "--no-overwrites",
        "--print", "after_move:filepath",
        url,
    ]
    subprocess.run(cmd, check=True)


def main(argv: list[str] | None = None) -> None:
    """引数に URL を渡せばそれだけ、無ければ videos.txt の全件。

    ``--no-overwrites`` を付けてあるので、既に落とした動画は飛ばされる。
    """
    config.ensure_dirs()
    urls = list(argv) if argv else config.videos()
    if not urls:
        raise SystemExit(f"対象がありません。{config.VIDEO_LIST} に URL を書いてください")
    for url in urls:
        print(f"=== {url}")
        download(url)


if __name__ == "__main__":
    main(sys.argv[1:])
