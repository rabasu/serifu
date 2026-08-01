"""名前文字の縦・横位置を実測してアンカーを確定する。

名前は白文字。帯 (y=712..782) の中で「ほぼ白」の画素がどの行・列に出るかを見る。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

# 本文ボックスの白い上枠 (y>=774) と、タブ上端の白線を避けた内側だけを見る
BAND_Y = (726, 772)
BAND_X = (470, 1470)


def profile(path: Path) -> None:
    a = np.asarray(Image.open(path).convert("RGB")).astype(int)
    band = a[BAND_Y[0]:BAND_Y[1], BAND_X[0]:BAND_X[1]]
    white = (band.min(axis=2) > 225)

    rows = white.mean(axis=1)
    hot_rows = [BAND_Y[0] + i for i, v in enumerate(rows) if v > 0.02]

    cols = white.mean(axis=0)
    hot = [i for i, v in enumerate(cols) if v > 0.06]
    runs = []
    if hot:
        start = prev = hot[0]
        for c in hot[1:]:
            if c - prev > 45:
                runs.append((BAND_X[0] + start, BAND_X[0] + prev))
                start = c
            prev = c
        runs.append((BAND_X[0] + start, BAND_X[0] + prev))
    print(f"{path.stem:22s} rows={hot_rows[:1]}..{hot_rows[-1:]} runs={runs}")


if __name__ == "__main__":
    for d in sys.argv[1:]:
        for p in sorted(Path(d).glob("sample_*.png")):
            profile(p)
