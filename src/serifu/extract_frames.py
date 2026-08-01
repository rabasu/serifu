"""Step 2: ffmpeg でフレームを一定レートで抽出。

fps フィルタで CFR にするので、フレーム番号 n (1始まり) の再生位置は
``(n - 1) / FPS`` 秒で決まる。後段のタイムスタンプはこれを使う。

全画面を JPEG で残しておくと ROI を変えても再デコード無しで切り直せるので、
ROI 確定前のこの段階では敢えてクロップしない。

    python -m serifu.extract_frames [video_id ...]
"""
from __future__ import annotations

import subprocess
import sys

from serifu import config


def extract(video_id: str, fps: float = config.FPS) -> int:
    src = config.VIDEO_DIR / f"{video_id}.mp4"
    outdir = config.FRAME_DIR / video_id
    outdir.mkdir(parents=True, exist_ok=True)

    existing = list(outdir.glob("*.jpg"))
    if existing:
        print(f"{video_id}: {len(existing)} frames already extracted, skip")
        return len(existing)

    subprocess.run(
        [config.ffmpeg(), "-hide_banner", "-loglevel", "error", "-y",
         "-i", str(src),
         "-vf", f"fps={fps}",
         "-q:v", "3",
         str(outdir / "%06d.jpg")],
        check=True,
    )
    n = len(list(outdir.glob("*.jpg")))
    print(f"{video_id}: {n} frames @ {fps}fps")
    return n


def frame_time(index: int, fps: float = config.FPS) -> float:
    """1始まりのフレーム番号 -> 秒。"""
    return (index - 1) / fps


def timestamp(seconds: float) -> str:
    h, rem = divmod(int(seconds), 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def main() -> None:
    config.ensure_dirs()
    ids = sys.argv[1:] or [p.stem for p in sorted(config.VIDEO_DIR.glob("*.mp4"))]
    for vid in ids:
        extract(vid)


if __name__ == "__main__":
    main()
