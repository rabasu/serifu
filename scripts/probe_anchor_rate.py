"""検出されたタブが定位置に載っている割合を、正解／誤検出それぞれで測る。

「定位置でなければ採用しない」を条件に足すかどうかの判断材料。
本物を落とす率と、誤検出を消せる率のトレードオフを見る。
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict

from PIL import Image

from serifu import config, nametab

GOOD = ("灯花", "いろは", "ねむ", "鶴乃", "フェリシア", "御園かりん", "みふゆ",
        "やちょ", "十七夜", "静香", "さな", "ももこ", "月咲", "うい", "アリナ")
BAD = ("そういえば", "この", "ん", "あ", "え", "1", "やちよくの")
TOL = 16


def anchored(img: Image.Image, tab) -> bool:
    w, _ = img.size
    sx = w / nametab.REF_W
    left = round(nametab.ANCHOR_LEFT * sx)
    right = round(nametab.ANCHOR_RIGHT * sx)
    return abs(tab.x0 - left) <= TOL * sx or abs(tab.x1 - right) <= TOL * sx


def main() -> None:
    rows = [json.loads(l) for l in (config.DATA / "all_lines.jsonl").open(encoding="utf-8")]
    by_speaker: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_speaker[r["speaker"]].append(r)

    for label, names in (("GOOD", GOOD), ("BAD", BAD)):
        total = Counter()
        print(f"\n=== {label}")
        for want in names:
            hits = miss = 0
            for r in by_speaker.get(want, [])[:40]:
                f = round(r["start_sec"] * config.FPS) + 1
                p = config.FRAME_DIR / r["video_id"] / f"{f:06d}.jpg"
                if not p.exists():
                    continue
                img = Image.open(p).convert("RGB")
                tab = nametab.find_tab(img)
                if tab is None:
                    continue
                if anchored(img, tab):
                    hits += 1
                else:
                    miss += 1
            if hits + miss == 0:
                continue
            total["hit"] += hits
            total["miss"] += miss
            print(f"  {want:10s} 定位置 {hits:3d} / 定位置外 {miss:3d}")
        n = total["hit"] + total["miss"]
        if n:
            print(f"  -- 合計: 定位置 {total['hit']}/{n} = {total['hit'] / n:.0%}")


if __name__ == "__main__":
    main()
