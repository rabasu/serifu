"""ROI 決めのための下調べ: セリフウィンドウと名前タブの位置をピクセルから測る。"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image


def report(path: Path) -> None:
    img = np.asarray(Image.open(path).convert("RGB")).astype(int)
    h, w, _ = img.shape
    print(f"\n### {path.name}  {w}x{h}")

    # 本文ボックスは非常に明るい。行ごとの「明るい画素の割合」で上下端を探す
    bright = (img.min(axis=2) > 185)
    row_frac = bright.mean(axis=1)
    rows = [y for y in range(int(h * 0.6), h) if row_frac[y] > 0.30]
    if rows:
        print(f"本文ボックス 行範囲: y={rows[0]}..{rows[-1]}  (割合 {row_frac[rows[0]]:.2f}..)")
        y0, y1 = rows[0], rows[-1]
        band = bright[y0:y1]
        col_frac = band.mean(axis=0)
        cols = [x for x in range(w) if col_frac[x] > 0.5]
        if cols:
            print(f"本文ボックス 列範囲: x={cols[0]}..{cols[-1]}")

    # 名前タブ: 本文ボックスのすぐ上、くすんだタン色 (R>G>B, 中間の明るさ)
    if rows:
        top = rows[0]
        band_y0, band_y1 = top - 60, top - 2
        seg = img[band_y0:band_y1]
        r, g, b = seg[..., 0], seg[..., 1], seg[..., 2]
        tan = (r > 110) & (r < 215) & (r - b > 25) & (g > b) & (abs(r - g) < 60)
        col_frac = tan.mean(axis=0)
        cols = [x for x in range(w) if col_frac[x] > 0.5]
        if cols:
            # 連続領域に分割
            runs, start = [], cols[0]
            for a, bb in zip(cols, cols[1:]):
                if bb - a > 12:
                    runs.append((start, a))
                    start = bb
            runs.append((start, cols[-1]))
            runs = [rr for rr in runs if rr[1] - rr[0] > 40]
            print(f"名前タブ 帯 y={band_y0}..{band_y1}  検出 x区間: {runs}")


if __name__ == "__main__":
    for p in sys.argv[1:]:
        report(Path(p))
