"""対象キャラ名に似た話者名を洗い出し、その名前タブを実際に切り出して並べる。

短い名前の寄せは文字列だけでは安全に決められない（``灯を``→``灯花`` と
``月夜``→``月咲`` が区別できない）。そこで候補を目で確かめてから
別名として登録するために、根拠になる画像を出す。

    python scripts/check_target_variants.py 灯花
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

from PIL import Image, ImageDraw

from serifu import config, nametab

OUT = config.PREVIEW_DIR / "target_variants"


def main() -> None:
    target = sys.argv[1] if len(sys.argv) > 1 else "灯花"
    rows = [json.loads(l) for l in (config.DATA / "all_lines.jsonl").open(encoding="utf-8")]

    counts = Counter(r["speaker"] for r in rows if r["speaker"])
    cands = sorted(
        ((SequenceMatcher(None, n, target).ratio(), n, c) for n, c in counts.items()),
        reverse=True,
    )
    print(f"target={target!r}  類似する話者名:")
    picked = []
    for ratio, name, c in cands[:12]:
        mark = "  <-- 対象" if name == target else ""
        print(f"  {ratio:.2f}  {c:5d}  {name!r}{mark}")
        if name != target and ratio >= 0.4:
            picked.append(name)

    # 候補ごとに実フレームの名前タブを切り出して1枚にまとめる
    by_name: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        if r["speaker"] in picked:
            by_name[r["speaker"]].append(r)

    OUT.mkdir(parents=True, exist_ok=True)
    tiles = []
    for name, items in by_name.items():
        for r in items[:4]:
            frame = round(r["start_sec"] * config.FPS) + 1
            path = config.FRAME_DIR / r["video_id"] / f"{frame:06d}.jpg"
            if not path.exists():
                continue
            img = Image.open(path).convert("RGB")
            crop = nametab.crop_name(img)
            if crop is not None:
                tiles.append((f"{name} @{r['timestamp']}", crop))

    if tiles:
        cw = max(c.width for _, c in tiles)
        ch = max(c.height for _, c in tiles) + 16
        sheet = Image.new("RGB", (cw + 220, ch * len(tiles)), (25, 25, 25))
        d = ImageDraw.Draw(sheet)
        for i, (label, c) in enumerate(tiles):
            sheet.paste(c, (0, i * ch))
            d.text((cw + 6, i * ch + 8), label, fill=(255, 255, 0))
        sheet.save(OUT / "sheet.png")
        print(f"\n-> {OUT / 'sheet.png'}  ({len(tiles)} tiles)")
    else:
        print("\n候補なし")


if __name__ == "__main__":
    main()
