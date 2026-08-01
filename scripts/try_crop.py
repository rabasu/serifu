"""候補 ROI を切り出して目視確認するための使い捨てスクリプト。"""
from __future__ import annotations

import pathlib

from PIL import Image

OUT = pathlib.Path("data/preview/probe/crops")
OUT.mkdir(parents=True, exist_ok=True)

CANDIDATES = {
    "name": (470, 716, 1465, 780),
    "text": (505, 790, 1450, 1005),
}

for stem in ("t600", "t900"):
    img = Image.open(f"data/preview/probe/{stem}.png").convert("RGB")
    for key, box in CANDIDATES.items():
        img.crop(box).save(OUT / f"{stem}__{key}.png")
print("wrote", OUT)
