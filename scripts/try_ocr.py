"""ROI 候補を manga-ocr にかけて読めるか確かめる使い捨てスクリプト。"""
from __future__ import annotations

import sys
from pathlib import Path

from manga_ocr import MangaOcr
from PIL import Image

# フレーム幅・高さに対する割合 (1920x1080 での実測から算出)
CAND = {
    "name_band": (470 / 1920, 716 / 1080, 1465 / 1920, 780 / 1080),
    "text": (505 / 1920, 790 / 1080, 1450 / 1920, 1005 / 1080),
}

OUT = Path("data/preview/ocr_try")
OUT.mkdir(parents=True, exist_ok=True)


def main() -> None:
    paths = [Path(p) for p in sys.argv[1:]]
    mocr = MangaOcr()
    for p in paths:
        img = Image.open(p).convert("RGB")
        w, h = img.size
        print(f"\n--- {p.name} ({w}x{h})")
        for key, (l, t, r, b) in CAND.items():
            crop = img.crop((round(l * w), round(t * h), round(r * w), round(b * h)))
            crop.save(OUT / f"{p.stem}__{key}.png")
            print(f"  {key:10s}: {mocr(crop)!r}")


if __name__ == "__main__":
    main()
