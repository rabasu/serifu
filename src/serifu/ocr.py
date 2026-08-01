"""Step 4: 各フレームの ROI を manga-ocr にかける。

3.5万フレーム x 2 ROI を素直に回すと無駄が多いので2段の枝刈りを入れている。

1. ウィンドウ有無ゲート
   本文ボックスは半透明の明るい板。本文 ROI の明るい画素の割合が閾値未満なら
   セリフは出ていないので OCR ごと飛ばす（実測で 表示あり>=0.87 / なし<=0.02 と
   綺麗に分離した）。加えて、ボックス内に暗い画素＝文字がある事も確認する。

2. 差分スキップ
   文字送りが終わったセリフはタップされるまで静止するので、同じ絵が何十フレームも続く。
   本文 ROI を 160x40 に縮めた2値シグネチャが直前と一致したら OCR せず前回結果を使う。
   1文字増えれば必ずビットが変わる粒度にしてある。
   ただし ROI の右下には点滅する送り矢印が入っていて毎フレーム絵が変わるので、
   シグネチャからはその領域を外す（OCR には元の ROI をそのまま渡す）。
   JPEG のノイズで数ビット動く分はハミング距離のしきい値で吸収する。

    python -m serifu.ocr                  # 未処理の動画だけ
    python -m serifu.ocr <video_id> ...   # 動画を指定
    python -m serifu.ocr --force          # 検出やしきい値を変えたとき全部やり直す
    python -m serifu.ocr --limit 1500     # 先頭だけ（動作確認用）
"""
from __future__ import annotations

import argparse
import json
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from serifu import config, dedupe, extract_frames, nametab, roi, speakers

# ウィンドウ有無の判定
BRIGHT_LEVEL = 180
BRIGHT_MIN = 0.60
DARK_LEVEL = 120
DARK_RANGE = (0.004, 0.40)

# 差分シグネチャ
SIG_SIZE = (160, 40)
SIG_LEVEL = 150
SIG_RIGHT_CUT = 0.87   # 右下の点滅する送り矢印を外す（本文はここまで届かない）
SIG_TOLERANCE = 12     # JPEG ノイズ由来の揺れを許容するハミング距離

PREFETCH = 8


def signature(text_crop: Image.Image) -> np.ndarray:
    w, h = text_crop.size
    body = text_crop.crop((0, 0, round(w * SIG_RIGHT_CUT), h))
    small = body.convert("L").resize(SIG_SIZE, Image.BILINEAR)
    return np.asarray(small) < SIG_LEVEL


def same_frame(a: np.ndarray | None, b: np.ndarray) -> bool:
    return a is not None and int(np.count_nonzero(a ^ b)) <= SIG_TOLERANCE


def window_visible(text_crop: Image.Image) -> bool:
    a = np.asarray(text_crop.convert("RGB"))
    lo = a.min(axis=2)
    if (lo > BRIGHT_LEVEL).mean() < BRIGHT_MIN:
        return False
    dark = float((lo < DARK_LEVEL).mean())
    return DARK_RANGE[0] <= dark <= DARK_RANGE[1]


def _load(path: Path) -> tuple[Path, Image.Image]:
    with Image.open(path) as im:
        return path, im.convert("RGB")


def _prefetched(paths: list[Path], pool: ThreadPoolExecutor, depth: int):
    """先読みを depth 枚に制限して流す。

    ``Executor.map`` は全件を即座に submit するため、3万枚を一気に
    デコードしてメモリを食い潰す。ここでは窓を固定して回す。
    """
    it = iter(paths)
    pending: deque = deque()
    for p in it:
        pending.append(pool.submit(_load, p))
        if len(pending) >= depth:
            break
    while pending:
        yield pending.popleft().result()
        nxt = next(it, None)
        if nxt is not None:
            pending.append(pool.submit(_load, nxt))


def run(video_id: str, limit: int | None = None) -> Path:
    from manga_ocr import MangaOcr

    frames = sorted((config.FRAME_DIR / video_id).glob("*.jpg"))
    if limit:
        frames = frames[:limit]
    out_path = config.OCR_DIR / f"{video_id}.jsonl"
    # 完走したときだけ本来の名前にする。途中で止めた結果が「処理済み」に
    # 見えてしまうと、動画を足したときに壊れたまま残る
    tmp_path = out_path.with_suffix(".jsonl.part")
    config.OCR_DIR.mkdir(parents=True, exist_ok=True)

    mocr = MangaOcr()
    prev_sig: np.ndarray | None = None
    text = ""
    speaker = ""
    need_name = True
    ocr_calls = 0
    started = time.time()

    with tmp_path.open("w", encoding="utf-8") as fh, ThreadPoolExecutor(PREFETCH) as pool:
        for i, (path, img) in enumerate(_prefetched(frames, pool, PREFETCH), start=1):
            index = int(path.stem)
            sec = extract_frames.frame_time(index)
            text_crop = roi.crop_text(img)

            if not window_visible(text_crop):
                prev_sig = None
                text = speaker = ""
                need_name = True
                continue

            sig = signature(text_crop)
            if not same_frame(prev_sig, sig):
                new_text = mocr(text_crop).strip()
                ocr_calls += 1
                prev_sig = sig
                # 本文が「伸びていない」＝別のセリフが始まった合図。
                # 名前欄はセリフが切り替わるときにしか変わらないので、
                # ここでだけ読み直せば1発話につき1回で済む。
                # 本文が変わるたびに読み直すと、静止している同じタブから
                # 毎回違う読みが出て話者がブレる（灯花 → ．．． → ん のように）。
                if not dedupe.is_growth(text, new_text):
                    need_name = True
                text = new_text

            if need_name:
                name_crop = nametab.crop_name(img)
                speaker = mocr(name_crop).strip() if name_crop is not None else ""
                if name_crop is not None:
                    ocr_calls += 1
                # 表示され始めの数フレームはタブが出そろっていないことがあるので、
                # 中身が取れるまで次フレームで読み直す
                need_name = not speakers.clean(speaker)

            fh.write(json.dumps({
                "frame": index, "sec": round(sec, 2),
                "speaker": speaker, "text": text,
            }, ensure_ascii=False) + "\n")

            if i % 1000 == 0:
                el = time.time() - started
                print(f"  {video_id} {i}/{len(frames)}  ocr={ocr_calls}  "
                      f"{i / el:.1f} fps  elapsed {el / 60:.1f}m", flush=True)

    tmp_path.replace(out_path)
    el = time.time() - started
    print(f"{video_id}: {len(frames)} frames, {ocr_calls} OCR calls, {el / 60:.1f} min -> {out_path}")
    return out_path


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="ROI を manga-ocr にかける")
    parser.add_argument("video_id", nargs="*", help="省略時は data/frames 以下すべて")
    parser.add_argument("--limit", type=int, help="先頭 N フレームだけ処理（動作確認用）")
    parser.add_argument("--force", action="store_true",
                        help="処理済みの動画もやり直す（検出やしきい値を変えたとき）")
    args = parser.parse_args(argv)

    ids = args.video_id or [
        p.name for p in sorted(config.FRAME_DIR.iterdir()) if p.is_dir()
    ]
    for vid in ids:
        done = config.OCR_DIR / f"{vid}.jsonl"
        if done.exists() and not args.force and not args.limit:
            print(f"{vid}: 済み、スキップ ({done})")
            continue
        run(vid, args.limit)


if __name__ == "__main__":
    main()
