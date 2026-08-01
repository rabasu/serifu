"""名前タブ検出 + OCR の確認。検出結果を並べたシートも書き出す。"""
from __future__ import annotations

import sys
from pathlib import Path

from manga_ocr import MangaOcr
from PIL import Image, ImageDraw

from serifu import nametab

OUT = Path("data/preview/nametab")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for d in sys.argv[1:]:
        p = Path(d)
        paths.extend(sorted(p.glob("sample_*.png")) if p.is_dir() else [p])

    mocr = MangaOcr()
    crops = []
    for p in paths:
        img = Image.open(p).convert("RGB")
        tab = nametab.find_tab(img)
        if tab is None:
            print(f"{p.stem:22s} tab=None")
            crops.append((p.stem, None, ""))
            continue
        crop = nametab.crop_name(img)
        text = mocr(crop)
        print(f"{p.stem:22s} x={tab.x0}..{tab.x1} -> {text!r}")
        crop.save(OUT / f"{p.stem}.png")
        crops.append((p.stem, crop, text))

    valid = [(s, c) for s, c, _ in crops if c is not None]
    if valid:
        cw = max(c.width for _, c in valid)
        ch = max(c.height for _, c in valid)
        sheet = Image.new("RGB", (cw, ch * len(valid)), (25, 25, 25))
        d = ImageDraw.Draw(sheet)
        for i, (stem, c) in enumerate(valid):
            sheet.paste(c, (0, i * ch))
            d.text((2, i * ch + 2), stem.split("_")[1], fill=(255, 255, 0))
        sheet.save(OUT / "_sheet.png")
        print("sheet:", OUT / "_sheet.png")


if __name__ == "__main__":
    main()
