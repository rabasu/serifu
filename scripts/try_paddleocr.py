"""manga-ocr と PaddleOCR を同じ ROI で読み比べる使い捨てスクリプト。

小さい仮名の誤読（や→ゃ など）が manga-ocr 固有の癖（正方形への非等方リサイズ、
「文字なし」を出せない生成デコーダ）由来かどうかを確かめるための比較用。

セットアップ（別途、通常の requirements.txt には入れていない）:

    .venv/Scripts/python.exe -m pip install paddleocr

初回実行時に PP-OCRv6 の日本語モデルを自動ダウンロードする（要ネット接続）。

    .venv/Scripts/python.exe scripts/try_paddleocr.py data/preview/<video_id>/sample_*.png
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

# フレーム幅・高さに対する割合 (1920x1080 での実測から算出。try_ocr.py と同一)
CAND = {
    "name_band": (470 / 1920, 716 / 1080, 1465 / 1920, 780 / 1080),
    "text": (505 / 1920, 790 / 1080, 1450 / 1920, 1005 / 1080),
}

OUT = Path("data/preview/ocr_compare")
OUT.mkdir(parents=True, exist_ok=True)


def paddle_read(ocr, crop: Image.Image) -> str:
    """検出された行を上から順に連結して1つの文字列にする。

    manga-ocr は複数行のセリフを改行なしの1文字列で返すので、比較のため
    PaddleOCR 側も行ボックスの y 座標でソートして連結する。
    """
    import numpy as np

    # ReadImage(format="BGR") は ndarray をそのまま BGR として扱う（RGB->BGR
    # 変換はしてくれない）ので、ここで反転しておく
    rgb = np.asarray(crop.convert("RGB"))
    bgr = rgb[:, :, ::-1]
    result = ocr.predict(bgr)
    if not result:
        return ""
    res = result[0]
    texts = res.get("rec_texts") or []
    boxes = res.get("rec_boxes")
    if boxes is not None and len(boxes) == len(texts):
        order = sorted(range(len(texts)), key=lambda i: boxes[i][1])
        texts = [texts[i] for i in order]
    return "".join(texts)


def main() -> None:
    paths = [Path(p) for p in sys.argv[1:]]
    if not paths:
        print(__doc__)
        return

    from manga_ocr import MangaOcr
    from paddleocr import PaddleOCR

    mocr = MangaOcr()
    # 単一行/短文の切り出しなので、文書向けの前処理は落として素の検出+認識だけ使う
    ocr = PaddleOCR(
        lang="japan",
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
    )

    for p in paths:
        img = Image.open(p).convert("RGB")
        w, h = img.size
        print(f"\n--- {p.name} ({w}x{h})")
        for key, (l, t, r, b) in CAND.items():
            crop = img.crop((round(l * w), round(t * h), round(r * w), round(b * h)))
            crop.save(OUT / f"{p.stem}__{key}.png")
            mocr_text = mocr(crop)
            paddle_text = paddle_read(ocr, crop)
            print(f"  {key:10s} manga-ocr : {mocr_text!r}")
            print(f"  {key:10s} paddleocr : {paddle_text!r}")


if __name__ == "__main__":
    main()
