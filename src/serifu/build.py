"""Step 5-6: OCR 結果を発話単位に畳み込み、成果物2ファイルを書き出す。

    data/all_lines.jsonl        全キャラ分（話者名・セリフ・タイムスタンプ）
    data/character_lines.txt    対象キャラのセリフ一行一発話

    python -m serifu.build [--report]
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from serifu import config, dedupe, extract_frames, speakers

# ゲーム内の表示名は姓なしの「灯花」。
# 「灯を」は OCR の誤読だが、2文字名は1文字違いでも別人でありうる（月夜/月咲）ため
# speakers.snap の自動補正では意図的に寄せていない。ここに載せているのは
# scripts/check_target_variants.py で名前タブの画像を実際に確認したものだけ。
TARGET_ALIASES = ("灯花", "灯を")


def load_observations(path: Path) -> list[dedupe.Observation]:
    obs = []
    for raw in path.open(encoding="utf-8"):
        r = json.loads(raw)
        obs.append(dedupe.Observation(
            frame=r["frame"], sec=r["sec"], speaker=r["speaker"], text=r["text"],
        ))
    return obs


def build() -> tuple[list[dict], dict[str, int], dict[str, str]]:
    records: list[dict] = []
    for path in sorted(config.OCR_DIR.glob("*.jsonl")):
        video_id = path.stem
        utterances = dedupe.collapse(load_observations(path))
        for u in utterances:
            records.append({
                "video_id": video_id,
                "speaker": u.speaker,
                "text": u.text,
                "start_sec": round(u.start_sec, 2),
                "end_sec": round(u.end_sec, 2),
                "timestamp": extract_frames.timestamp(u.start_sec),
                "frames": u.frames,
            })

    fixed, roster, changes = speakers.resolve([r["speaker"] for r in records])
    for r, name in zip(records, fixed):
        r["speaker"] = name
    return records, roster, changes


def write(records: list[dict]) -> tuple[Path, Path]:
    config.DATA.mkdir(parents=True, exist_ok=True)
    all_path = config.DATA / "all_lines.jsonl"
    with all_path.open("w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")

    target = [
        r for r in records
        if speakers.matches_target(r["speaker"], config.TARGET_CHARACTER, TARGET_ALIASES)
    ]
    char_path = config.DATA / "character_lines.txt"
    body = "".join(r["text"] + "\n" for r in target)
    char_path.write_text(body, encoding="utf-8")
    return all_path, char_path


def main() -> None:
    records, roster, changes = build()
    all_path, char_path = write(records)

    target_n = sum(
        1 for r in records
        if speakers.matches_target(r["speaker"], config.TARGET_CHARACTER, TARGET_ALIASES)
    )
    print(f"utterances: {len(records)}")
    print(f"{config.TARGET_CHARACTER}: {target_n}")
    print(f"-> {all_path}")
    print(f"-> {char_path}")

    if "--report" in sys.argv:
        print("\n名簿 (出現回数):")
        for name, c in sorted(roster.items(), key=lambda kv: -kv[1]):
            print(f"  {c:5d}  {name}")
        unknown = Counter(
            r["speaker"] for r in records if r["speaker"] and r["speaker"] not in roster
        )
        print("\n名簿外として残った名前:")
        for name, c in unknown.most_common(30):
            print(f"  {c:5d}  {name!r}")
        print("\n寄せた対応:")
        for k, v in sorted(changes.items()):
            print(f"  {k!r} -> {v!r}")
        blank = sum(1 for r in records if not r["speaker"])
        print(f"\n話者不明の発話: {blank}")


if __name__ == "__main__":
    main()
