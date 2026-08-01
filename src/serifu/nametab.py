"""名前タブの検出.

本文ボックスの位置は固定だが、話者名タブは話者に合わせて水平位置が変わる。
帯全体をそのまま OCR にかけると背景の絵に引きずられて manga-ocr が幻覚を起こす
（実測で ``月夜`` → ``．．．``、``フェリシア`` → ``そういうことで、``）ので、
名前が載っている範囲だけを切り出してから OCR する。

前提（実データで確認済み）
--------------------------
- 名前タブは必ず本文ボックスの真上にあり、同じ動画では y 位置が変わらない
- 本文ボックスが出ていないときに名前タブだけが出ることはない（呼び出し側で担保）
- x 位置は可変だが取りうる形は3つだけで、同時に複数は出ない

3つのスロットは 1920x1080 換算で:

======  ========  ===========================
スロット  そろえ方   位置
======  ========  ===========================
左       左そろえ   x0 = 559
中       左そろえ   x0 = 860
右       右そろえ   x1 = 1361
======  ========  ===========================

自由に探すのをやめてこの3か所だけを見るのが要点。背景の明るい部分を
タブと誤認する事故（服の一部を掴んで manga-ocr が ``そういえば`` などと
幻覚する）は、「文字の端が定位置にぴったり来ていること」を条件にすると
ほとんど消える。
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image

# --- 1920x1080 基準の実測値（他解像度へは割合で換算） ---
REF_W, REF_H = 1920, 1080
BAND_Y = (722, 776)      # 名前文字が載る帯（本文ボックス上枠の直前まで）

# (そろえ方, 位置) — "left" は名前の左端、"right" は右端がここに来る
SLOTS: tuple[tuple[str, int], ...] = (
    ("left", 559),
    ("left", 860),
    ("right", 1361),
)
ANCHOR_TOL = 10          # 定位置とのずれの許容
MAX_NAME_W = 340         # 実測の最長は 御園かりん の 254px

WHITE_THRESHOLD = 212
MAX_SATURATION = 80      # 名前は白抜き＝無彩色。彩度の高い明るい背景を除く

GLYPH_H = (11, 46)       # 文字パーツの高さ
GLYPH_W = (2, 56)        # 文字パーツの幅
MIN_AREA = 30

# こ・ニ・ー のように細い横棒だけで出来た字は上の高さ条件に落ちて名前の末尾が
# 切れる（ももこ が もも になる）。定位置の判定には使わず、連結だけに使う。
THIN_H = (4, 46)
THIN_W = (6, 60)
THIN_MIN_AREA = 14

CLUSTER_GAP = 30         # このピクセル以内なら同じ名前の一部とみなす
PAD_X = 10


@dataclass
class Tab:
    x0: int
    x1: int
    slot: int
    area: int


def _s(v: int, size: int, ref: int) -> int:
    return round(v * size / ref)


def _geom(size: tuple[int, int]):
    w, h = size
    band_y = (_s(BAND_Y[0], h, REF_H), _s(BAND_Y[1], h, REF_H))
    return band_y, w / REF_W, h / REF_H


def band_bounds(size: tuple[int, int]) -> tuple[int, int]:
    """名前帯の上下端（画素）。確認画像を描くときに使う。"""
    return _geom(size)[0]


def _components(img: Image.Image) -> tuple[list[tuple[int, int, int]], list[tuple[int, int, int]]]:
    """帯の中の白い連結成分を (文字らしいもの, 細いもの) に分けて返す。

    白の判定に明るさだけを使ってはいけない。輝度でしきい値を切ると夕焼けの
    ススキのような彩度の高い明るい背景まで白文字扱いになる（実測: 名前文字の
    明部の彩度は 34〜38、夕日のススキは 165）。
    """
    w, h = img.size
    band_y, sx, sy = _geom((w, h))
    band = np.asarray(img.convert("RGB"))[band_y[0]:band_y[1]]

    gray = cv2.cvtColor(band, cv2.COLOR_RGB2GRAY)
    sat = band.max(axis=2).astype(int) - band.min(axis=2).astype(int)
    binary = ((gray > WHITE_THRESHOLD) & (sat < MAX_SATURATION)).astype(np.uint8) * 255
    n, _, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)

    glyphs: list[tuple[int, int, int]] = []
    thin: list[tuple[int, int, int]] = []
    for i in range(1, n):
        x, _y, cw, ch, area = stats[i]
        box = (int(x), int(x + cw), int(area))
        if (GLYPH_H[0] * sy <= ch <= GLYPH_H[1] * sy
                and GLYPH_W[0] * sx <= cw <= GLYPH_W[1] * sx
                and area >= MIN_AREA * sx * sy):
            glyphs.append(box)
        elif (THIN_H[0] * sy <= ch <= THIN_H[1] * sy
                and THIN_W[0] * sx <= cw <= THIN_W[1] * sx
                and area >= THIN_MIN_AREA * sx * sy):
            thin.append(box)
    return glyphs, thin


def _grow(seed: tuple[int, int, int], parts: list[tuple[int, int, int]],
          direction: str, gap: float, limit: float) -> tuple[int, int, int]:
    """定位置に接した成分から、同じ名前に属する成分をつないで範囲を広げる。"""
    x0, x1, area = seed
    changed = True
    while changed:
        changed = False
        for px0, px1, parea in parts:
            if direction == "right":
                if x1 <= px0 <= x1 + gap and px1 - x0 <= limit:
                    x1, area, changed = max(x1, px1), area + parea, True
            else:
                if x0 - gap <= px1 <= x0 and x1 - px0 <= limit:
                    x0, area, changed = min(x0, px0), area + parea, True
    return x0, x1, area


def find_tab(img: Image.Image) -> Tab | None:
    """3つの定位置のどれに名前が載っているかを判定する。無ければ None。"""
    glyphs, thin = _components(img)
    if not glyphs:
        return None

    w, _ = img.size
    _, sx, _ = _geom(img.size)
    tol = ANCHOR_TOL * sx
    gap = CLUSTER_GAP * sx
    limit = MAX_NAME_W * sx
    parts = glyphs + thin

    best: Tab | None = None
    for slot, (align, anchor_ref) in enumerate(SLOTS):
        anchor = _s(anchor_ref, w, REF_W)
        # 定位置に接する成分は細い字でもよい。``ももこ`` の ``こ`` のように
        # 横棒だけの字が名前の端に来ると、文字パーツ条件では種にできない。
        if align == "left":
            seeds = [p for p in parts if abs(p[0] - anchor) <= tol]
            if not seeds:
                continue
            x0, x1, area = _grow(min(seeds, key=lambda p: p[0]), parts, "right", gap, limit)
            x0 = anchor
        else:
            seeds = [p for p in parts if abs(p[1] - anchor) <= tol]
            if not seeds:
                continue
            x0, x1, area = _grow(max(seeds, key=lambda p: p[1]), parts, "left", gap, limit)
            x1 = anchor

        # ただし、まとまりの中に「文字らしい」成分が最低1つ無いものは採らない。
        # 細い明るい線が偶然定位置に接しただけ、という誤検出を防ぐ。
        if not any(x0 <= g[0] and g[1] <= x1 for g in glyphs):
            continue

        if best is None or area > best.area:
            best = Tab(x0=x0, x1=x1, slot=slot, area=area)
    return best


def crop_from(img: Image.Image, tab: Tab) -> Image.Image:
    """検出済みのタブ位置から名前部分を切り出す。"""
    w, h = img.size
    band_y, sx, _ = _geom((w, h))
    pad = round(PAD_X * sx)
    return img.crop((max(tab.x0 - pad, 0), band_y[0], min(tab.x1 + pad, w), band_y[1]))


def crop_name(img: Image.Image) -> Image.Image | None:
    """名前の文字が載っている範囲だけを切り出す。見つからなければ None。"""
    tab = find_tab(img)
    return None if tab is None else crop_from(img, tab)
