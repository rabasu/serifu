"""白文字しきい値を振って、既知の正解フレームで検出率を比べる。"""
from __future__ import annotations

from PIL import Image

from serifu import config, nametab

# (video_id, frame, 期待する名前) — 目視で確認済み
CASES = [
    ("XL1-mmvVNRc", 13085, "灯花"),
    ("XL1-mmvVNRc", 13088, "灯花"),
    ("XL1-mmvVNRc", 13092, "灯花"),
    ("XL1-mmvVNRc", 13095, "灯花"),
    ("XL1-mmvVNRc", 13084, "やちよ"),
    ("XL1-mmvVNRc", 13096, "万年桜のウワサ"),
]

# 期待する x 範囲（アンカー基準）。合っているかを座標で判定する
EXPECT_X = {
    "灯花": (559, 615),
    "やちよ": (1276, 1361),
    "万年桜のウワサ": (1156, 1360),
}


def main() -> None:
    for th in (160, 170, 180, 190, 200, 212):
        nametab.WHITE_THRESHOLD = th
        ok = 0
        detail = []
        for vid, fr, want in CASES:
            img = Image.open(config.FRAME_DIR / vid / f"{fr:06d}.jpg").convert("RGB")
            tab = nametab.find_tab(img)
            if tab is None:
                detail.append(f"{fr}:None")
                continue
            ex = EXPECT_X[want]
            hit = abs(tab.x0 - ex[0]) <= 20 and abs(tab.x1 - ex[1]) <= 20
            ok += hit
            detail.append(f"{fr}:{'OK' if hit else 'NG'}({tab.x0}-{tab.x1})")
        print(f"threshold={th:3d}  {ok}/{len(CASES)}  " + " ".join(detail))


if __name__ == "__main__":
    main()
