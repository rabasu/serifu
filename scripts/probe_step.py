"""タブ上端の「段差」で本物のタブと背景を見分けられるか実測する。

タブは背景の上に貼られた明るい板なので、上端 (y~720) を境に
「すぐ上」と「すぐ下」で明度が跳ぶはず。背景の模様にはその段差が無い。
"""
from __future__ import annotations

import sys

import numpy as np
from PIL import Image

from serifu import config

ABOVE = (700, 716)   # タブより上
INSIDE = (726, 748)  # タブの内側（名前文字を含まない上寄り）


def step(path, x0: int, x1: int) -> tuple[float, float, float]:
    a = np.asarray(Image.open(path).convert("RGB")).astype(float)
    above = a[ABOVE[0]:ABOVE[1], x0:x1]
    inside = a[INSIDE[0]:INSIDE[1], x0:x1]
    # 白い文字は地の色ではないので除く
    ink = inside.min(axis=2) > 212
    base = inside[~ink] if (~ink).sum() > 20 else inside.reshape(-1, 3)
    lo, hi = above.mean(), base.mean()
    return lo, hi, hi - lo


def main() -> None:
    vid = sys.argv[1]
    frames = [int(x) for x in sys.argv[2].split(",")]
    regions = [tuple(int(v) for v in r.split("-")) for r in sys.argv[3].split(",")]
    for f in frames:
        p = config.FRAME_DIR / vid / f"{f:06d}.jpg"
        for x0, x1 in regions:
            lo, hi, d = step(p, x0, x1)
            print(f"frame {f}  x={x0}..{x1}   above={lo:6.1f}  inside={hi:6.1f}  step={d:+6.1f}")


if __name__ == "__main__":
    main()
