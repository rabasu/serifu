"""名前帯の画素値を列方向に間引いてダンプし、タブの実際の色/平坦さを確かめる。"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

Y0, Y1 = 718, 774


def main() -> None:
    for p in [Path(x) for x in sys.argv[1:]]:
        a = np.asarray(Image.open(p).convert("RGB")).astype(float)
        band = a[Y0:Y1]
        print(f"\n### {p.stem}   band y={Y0}..{Y1}")
        print(f"{'x':>5} {'R':>5} {'G':>5} {'B':>5} {'R-B':>5} {'std':>6}")
        for x in range(460, 1480, 30):
            col = band[:, x]
            ink = col.min(axis=1) > 215
            base = col[~ink] if (~ink).sum() > 5 else col
            r, g, b = base.mean(axis=0)
            std = base.mean(axis=1).std()
            print(f"{x:>5} {r:5.0f} {g:5.0f} {b:5.0f} {r-b:5.0f} {std:6.1f}")


if __name__ == "__main__":
    main()
