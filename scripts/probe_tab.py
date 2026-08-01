"""名前タブの水平位置がどう散らばるかを調べる。

タブは本文ボックス上端のすぐ上に貼り付く半透明のタン色板。
背景が透けるので色だけでは弱い。ここでは
「タブの上端がつくる水平エッジ」を手掛かりに区間を拾う。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

BAND = (700, 790)      # 名前タブが入る y 帯
BOX_TOP = 776          # 本文ボックス上端 (実測)


def tab_runs(path: Path) -> list[tuple[int, int]]:
    img = np.asarray(Image.open(path).convert("RGB")).astype(int)
    band = img[BAND[0]:BAND[1]]

    # タブ内側 (y=740..770) と タブより上 (y=705..715) の明度差を列ごとに見る。
    inner = band[40:70].mean(axis=(0, 2))
    above = band[5:15].mean(axis=(0, 2))
    # タブは背景より明るく持ち上がる
    lift = inner - above

    cols = np.where(lift > 22)[0]
    if len(cols) == 0:
        return []
    runs, start, prev = [], cols[0], cols[0]
    for c in cols[1:]:
        if c - prev > 20:
            runs.append((int(start), int(prev)))
            start = c
        prev = c
    runs.append((int(start), int(prev)))
    return [r for r in runs if r[1] - r[0] > 120]


def main() -> None:
    for p in sorted(Path(sys.argv[1]).glob("sample_*.png")):
        print(f"{p.name:28s} {tab_runs(p)}")


if __name__ == "__main__":
    main()
