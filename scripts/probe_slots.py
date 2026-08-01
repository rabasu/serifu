"""名前タブの定位置（スロット）を実データから割り出す。

名前欄の x 位置は可変だが取りうる形は数種類しかない、という前提のもとで
検出結果の x0 / x1 のヒストグラムを取る。本物の定位置は鋭いピークになり、
背景の誤検出はばらけるので分離できるはず。

    python scripts/probe_slots.py [step]
"""
from __future__ import annotations

import sys
from collections import Counter

from PIL import Image

from serifu import config, nametab, roi
from serifu.ocr import window_visible


def main() -> None:
    step = int(sys.argv[1]) if len(sys.argv) > 1 else 7
    for vid_dir in sorted(p for p in config.FRAME_DIR.iterdir() if p.is_dir()):
        frames = sorted(vid_dir.glob("*.jpg"))[::step]
        x0s: Counter[int] = Counter()
        x1s: Counter[int] = Counter()
        n_vis = n_tab = 0
        for p in frames:
            img = Image.open(p).convert("RGB")
            if not window_visible(roi.crop_text(img)):
                continue
            n_vis += 1
            tab = nametab.find_tab(img)
            if tab is None:
                continue
            n_tab += 1
            x0s[tab.x0] += 1
            x1s[tab.x1] += 1

        w = Image.open(frames[0]).size[0]
        print(f"\n### {vid_dir.name}  幅={w}  走査={len(frames)}  ウィンドウ有={n_vis}  タブ検出={n_tab}")
        print("  x0 上位:", [f"{x}({c})" for x, c in x0s.most_common(12)])
        print("  x1 上位:", [f"{x}({c})" for x, c in x1s.most_common(12)])


if __name__ == "__main__":
    main()
