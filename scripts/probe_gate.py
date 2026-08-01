"""本文ボックスの有無を判定する閾値を実測する。

ボックスは半透明の明るい板なので、本文 ROI 内の「明るい画素の割合」で判定できるはず。
セリフが出ているサンプルと出ていないサンプルで値が分離するか確かめる。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

from serifu import roi


def bright_fraction(img: Image.Image) -> float:
    a = np.asarray(roi.crop_text(img).convert("RGB"))
    return float((a.min(axis=2) > 180).mean())


def main() -> None:
    for d in sys.argv[1:]:
        print(f"\n### {d}")
        for p in sorted(Path(d).glob("sample_*.png")):
            img = Image.open(p).convert("RGB")
            print(f"{p.stem:22s} bright={bright_fraction(img):.3f}")


if __name__ == "__main__":
    main()
