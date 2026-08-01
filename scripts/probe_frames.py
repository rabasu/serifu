"""指定フレーム範囲の名前タブを切り出して OCR し、1枚のシートにまとめる。

    python scripts/probe_frames.py <video_id> <from> <to>
"""
from __future__ import annotations

import sys

from manga_ocr import MangaOcr
from PIL import Image, ImageDraw

from serifu import config, nametab

OUT = config.PREVIEW_DIR / "probe_frames"


def main() -> None:
    vid, lo, hi = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    OUT.mkdir(parents=True, exist_ok=True)
    mocr = MangaOcr()

    tiles = []
    for i in range(lo, hi + 1):
        path = config.FRAME_DIR / vid / f"{i:06d}.jpg"
        if not path.exists():
            continue
        img = Image.open(path).convert("RGB")
        tab = nametab.find_tab(img)
        if tab is None:
            print(f"{i:6d}  tab=None")
            continue
        crop = nametab.crop_name(img)
        text = mocr(crop)
        print(f"{i:6d}  x={tab.x0}..{tab.x1}  ({crop.width}x{crop.height})  -> {text!r}")
        tiles.append((f"{i} {text}", crop))

    if tiles:
        cw = max(c.width for _, c in tiles)
        ch = max(c.height for _, c in tiles) + 12
        sheet = Image.new("RGB", (cw + 260, ch * len(tiles)), (25, 25, 25))
        d = ImageDraw.Draw(sheet)
        for i, (label, c) in enumerate(tiles):
            sheet.paste(c, (0, i * ch))
            d.text((cw + 6, i * ch + 6), label, fill=(255, 255, 0))
        sheet.save(OUT / f"{vid}_{lo}_{hi}.png")
        print("->", OUT / f"{vid}_{lo}_{hi}.png")


if __name__ == "__main__":
    main()
