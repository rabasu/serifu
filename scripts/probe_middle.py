"""中央スロットのタブが左寄せ・右寄せ・中央寄せのどれかを見る。

名前の長さが違う例を集めて、x0 と x1 のどちらが揃うかを確かめる。
"""
from __future__ import annotations

from manga_ocr import MangaOcr
from PIL import Image

from serifu import config, nametab, roi
from serifu.ocr import window_visible


def main() -> None:
    mocr = MangaOcr()
    seen = set()
    rows = []
    for vid_dir in sorted(p for p in config.FRAME_DIR.iterdir() if p.is_dir()):
        w = Image.open(next(vid_dir.glob("*.jpg"))).size[0]
        scale = w / nametab.REF_W
        lo, hi = 780 * scale, 920 * scale
        for p in sorted(vid_dir.glob("*.jpg"))[::11]:
            img = Image.open(p).convert("RGB")
            if not window_visible(roi.crop_text(img)):
                continue
            tab = nametab.find_tab(img)
            if tab is None or not (lo <= tab.x0 <= hi):
                continue
            name = mocr(nametab.crop_from(img, tab)).strip()
            if name in seen:
                continue
            seen.add(name)
            rows.append((vid_dir.name, p.stem, round(tab.x0 / scale), round(tab.x1 / scale),
                         round((tab.x1 - tab.x0) / scale), name))
            if len(rows) >= 18:
                break
        if len(rows) >= 18:
            break

    print(f"{'video':14s} {'frame':7s} {'x0':>5} {'x1':>5} {'幅':>4}  name  (1080p換算)")
    for r in sorted(rows, key=lambda r: r[4]):
        print(f"{r[0][:13]:14s} {r[1]:7s} {r[2]:5d} {r[3]:5d} {r[4]:4d}  {r[5]!r}")


if __name__ == "__main__":
    main()
