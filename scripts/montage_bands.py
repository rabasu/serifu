"""名前帯を縦に連結して一覧できる画像にする（タブ位置の傾向を掴むため）。"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw

BAND = (470 / 1920, 712 / 1080, 1465 / 1920, 782 / 1080)


def main() -> None:
    srcdir = Path(sys.argv[1])
    out = Path(sys.argv[2])
    paths = sorted(srcdir.glob("sample_*.png"))
    crops = []
    for p in paths:
        img = Image.open(p).convert("RGB")
        w, h = img.size
        l, t, r, b = BAND
        crops.append((p.stem, img.crop((round(l * w), round(t * h), round(r * w), round(b * h)))))

    cw = max(c.width for _, c in crops)
    ch = max(c.height for _, c in crops)
    sheet = Image.new("RGB", (cw, ch * len(crops)), (20, 20, 20))
    d = ImageDraw.Draw(sheet)
    for i, (stem, c) in enumerate(crops):
        sheet.paste(c, (0, i * ch))
        d.text((4, i * ch + 2), stem.split("_")[1], fill=(255, 255, 0))
    sheet.save(out)
    print(out, sheet.size)


if __name__ == "__main__":
    main()
