"""Step 3a: ROI を目視で決めるためのサンプルフレームを抜く。

    python -m serifu.sample_frames <video_id> [n]
"""
from __future__ import annotations

import subprocess
import sys

from serifu import config


def probe_duration(path) -> float:
    out = subprocess.run(
        [config.ffmpeg().replace("ffmpeg", "ffprobe"),
         "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


def sample(video_id: str, n: int = 8) -> None:
    src = config.VIDEO_DIR / f"{video_id}.mp4"
    dur = probe_duration(src)
    outdir = config.PREVIEW_DIR / video_id
    outdir.mkdir(parents=True, exist_ok=True)

    # 冒頭のロゴ/タイトルを避けて 10%〜90% の範囲から等間隔で抜く
    for i in range(n):
        t = dur * (0.10 + 0.80 * i / max(n - 1, 1))
        dst = outdir / f"sample_{i:02d}_{int(t)}s.png"
        subprocess.run(
            [config.ffmpeg(), "-hide_banner", "-loglevel", "error", "-y",
             "-ss", f"{t:.2f}", "-i", str(src), "-frames:v", "1", str(dst)],
            check=True,
        )
        print(dst)


def main() -> None:
    config.ensure_dirs()
    vid = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    sample(vid, n)


if __name__ == "__main__":
    main()
