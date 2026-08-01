"""Step 3: セリフウィンドウの ROI 定義とプレビュー生成.

本文ボックスはフレーム内で位置が固定なので、割合指定の固定 ROI で切り出す
（1920x1080 と 1280x720 が混在するため画素ではなく割合で持つ）。
話者名タブだけは水平位置が動くので :mod:`serifu.nametab` で毎フレーム検出する。

    python -m serifu.roi preview <video_id>
"""
from __future__ import annotations

import sys

from PIL import Image, ImageDraw

from serifu import config, nametab

# 1920x1080 での実測値から算出した割合 (left, top, right, bottom)
TEXT_ROI = (505 / 1920, 790 / 1080, 1450 / 1920, 1005 / 1080)

# 名前タブが載る帯（確認画像に描く用。実際の切り出しは nametab が行う）
NAME_BAND = (
    (nametab.SLOTS[0][1] - 40) / 1920,
    nametab.BAND_Y[0] / 1080,
    (nametab.SLOTS[2][1] + 40) / 1920,
    nametab.BAND_Y[1] / 1080,
)


def to_px(box: tuple[float, float, float, float], size: tuple[int, int]) -> tuple[int, int, int, int]:
    w, h = size
    l, t, r, b = box
    return (round(l * w), round(t * h), round(r * w), round(b * h))


def crop_text(img: Image.Image) -> Image.Image:
    return img.crop(to_px(TEXT_ROI, img.size))


def crop_name(img: Image.Image) -> Image.Image | None:
    return nametab.crop_name(img)


def preview(video_id: str) -> None:
    srcdir = config.PREVIEW_DIR / video_id
    outdir = config.PREVIEW_DIR / f"{video_id}_roi"
    outdir.mkdir(parents=True, exist_ok=True)

    for src in sorted(srcdir.glob("sample_*.png")):
        img = Image.open(src).convert("RGB")
        marked = img.copy()
        d = ImageDraw.Draw(marked)
        d.rectangle(to_px(NAME_BAND, img.size), outline=(255, 200, 0), width=2)
        d.rectangle(to_px(TEXT_ROI, img.size), outline=(64, 200, 255), width=3)

        tab = nametab.find_tab(img)
        if tab is not None:
            band_y = nametab.band_bounds(img.size)
            d.rectangle((tab.x0, band_y[0], tab.x1, band_y[1]), outline=(255, 64, 64), width=3)
            nametab.crop_name(img).save(outdir / f"{src.stem}__name.png")
        crop_text(img).save(outdir / f"{src.stem}__text.png")
        marked.save(outdir / f"{src.stem}__marked.png")
    print(f"wrote {outdir}")


def main() -> None:
    if len(sys.argv) > 2 and sys.argv[1] == "preview":
        preview(sys.argv[2])
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
