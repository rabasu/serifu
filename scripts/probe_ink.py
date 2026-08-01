"""名前クロップに本当に文字が写っているかを測る指標を探す。

manga-ocr は空白を渡しても何か文字を返すので、OCR にかける前に
「これは文字だ」と言える条件が要る。既知の正解クロップと、
背景を掴んだ誤検出クロップで値が分離するかを見る。
"""
from __future__ import annotations

import json

import numpy as np
from PIL import Image

from serifu import config, nametab

GOOD = ("灯花", "いろは", "ねむ", "鶴乃", "フェリシア", "御園かりん", "みふゆ")
BAD = ("そういえば", "この", "ん", "あ", "え")


def metrics(img: Image.Image, tab) -> tuple[int, float, float]:
    """(文字らしい連結成分の数, 幅, タブ上端の色段差)"""
    import cv2

    band_y, search_x, sx, sy = nametab._geom(img.size)
    a = np.asarray(img.convert("RGB")).astype(int)

    seg = a[band_y[0]:band_y[1], tab.x0:tab.x1]
    ink = ((seg.min(axis=2) > nametab.WHITE_THRESHOLD)
           & (seg.max(axis=2) - seg.min(axis=2) < nametab.MAX_SATURATION))
    n, _, stats, _ = cv2.connectedComponentsWithStats(ink.astype(np.uint8) * 255, connectivity=8)
    parts = sum(
        1 for i in range(1, n)
        if stats[i][3] >= nametab.GLYPH_H[0] * sy and stats[i][4] >= nametab.MIN_AREA * sx * sy
    )

    # タブ上端をまたぐ色の跳び。地の板なら背景と不連続、服や壁なら連続
    top = band_y[0]
    above = a[max(top - 14, 0):top - 2, tab.x0:tab.x1].reshape(-1, 3).mean(axis=0)
    below = a[top + 6:top + 18, tab.x0:tab.x1].reshape(-1, 3).mean(axis=0)
    step = float(np.abs(above - below).mean())
    return parts, float(tab.x1 - tab.x0), step


def main() -> None:
    rows = [json.loads(l) for l in (config.DATA / "all_lines.jsonl").open(encoding="utf-8")]
    for label, names in (("GOOD", GOOD), ("BAD", BAD)):
        print(f"\n=== {label}")
        for want in names:
            vals = []
            for r in rows:
                if r["speaker"] != want:
                    continue
                f = round(r["start_sec"] * config.FPS) + 1
                p = config.FRAME_DIR / r["video_id"] / f"{f:06d}.jpg"
                if not p.exists():
                    continue
                img = Image.open(p).convert("RGB")
                tab = nametab.find_tab(img)
                if tab is None:
                    continue
                vals.append(metrics(img, tab))
                if len(vals) >= 12:
                    break
            if not vals:
                continue
            parts = np.array([v[0] for v in vals])
            width = np.array([v[1] for v in vals])
            step = np.array([v[2] for v in vals])
            print(f"  {want:10s} n={len(vals):2d}  parts={parts.min()}..{parts.max()}"
                  f"  width={width.min():.0f}..{width.max():.0f}"
                  f"  step={step.min():.1f}..{step.max():.1f}")


if __name__ == "__main__":
    main()
