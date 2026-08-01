"""パイプライン全体を通しで走らせる。

    python -m serifu.pipeline             # Step1 から順に（済みの動画は自動でスキップ）
    python -m serifu.pipeline --from ocr  # 途中の段から
    python -m serifu.pipeline --force     # 検出やしきい値を変えたとき全部やり直す

段の名前: download / frames / ocr / build

動画を足すときは videos.txt に URL を追記してそのまま実行すればよい。
DL・フレーム抽出・OCR はいずれも済みの動画を飛ばすので、追加分だけが処理される。
成果物は毎回 data/ocr/*.jsonl 全部から作り直すため、既存のセリフはそのまま残る。
"""
from __future__ import annotations

import sys

from serifu import build, config, download, extract_frames, ocr

STAGES = ("download", "frames", "ocr", "build")


def main() -> None:
    start = "download"
    if "--from" in sys.argv:
        start = sys.argv[sys.argv.index("--from") + 1]
    if start not in STAGES:
        raise SystemExit(f"--from は {STAGES} のいずれか")
    todo = STAGES[STAGES.index(start):]

    force = "--force" in sys.argv
    config.ensure_dirs()
    if "download" in todo:
        print("== Step1 download")
        download.main()
    if "frames" in todo:
        print("== Step2 extract frames")
        extract_frames.main()
    if "ocr" in todo:
        print("== Step4 ocr")
        ocr.main(["--force"] if force else [])
    if "build" in todo:
        print("== Step5-6 dedupe & build")
        build.main()


if __name__ == "__main__":
    main()
