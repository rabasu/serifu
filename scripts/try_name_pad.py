"""名前クロップの余白・拡大率を変えて OCR 精度を比べる。"""
from __future__ import annotations

import sys
from pathlib import Path

from manga_ocr import MangaOcr
from PIL import Image

from serifu import nametab


def padded(img: Image.Image, tab, pad: int, scale: int) -> Image.Image:
    w, h = img.size
    band_y, _, sx, _ = nametab._geom((w, h))
    p = round(pad * sx)
    crop = img.crop((max(tab.x0 - p, 0), band_y[0], min(tab.x1 + p, w), band_y[1]))
    if scale > 1:
        crop = crop.resize((crop.width * scale, crop.height * scale), Image.LANCZOS)
    return crop


def main() -> None:
    mocr = MangaOcr()
    paths = sorted(Path(sys.argv[1]).glob("sample_*.png"))
    variants = [(10, 1), (10, 2), (18, 1), (18, 2)]
    print(f"{'sample':22s} " + "  ".join(f"pad{p}x{s}" for p, s in variants))
    for p in paths:
        img = Image.open(p).convert("RGB")
        tab = nametab.find_tab(img)
        if tab is None:
            continue
        cells = []
        for pad, scale in variants:
            cells.append(repr(mocr(padded(img, tab, pad, scale))))
        print(f"{p.stem:22s} " + "  ".join(f"{c:12s}" for c in cells))


if __name__ == "__main__":
    main()
