# serifu

YouTube のゲーム動画（マギアレコード）から、画面内のセリフウィンドウを
OCR して発話単位のテキストに起こすツール。既定の対象キャラは **里見灯花**
（ゲーム内の表示名は姓なしの「灯花」）。

## 成果物

| ファイル | 内容 |
|---|---|
| `data/character_lines.txt` | 対象キャラのセリフ。一行一発話 |
| `data/all_lines.jsonl` | 全キャラ分。`video_id` / `speaker` / `text` / `start_sec` / `end_sec` / `timestamp` / `frames` |

## セットアップ

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m pip install -e .   # これで PYTHONPATH が要らなくなる
winget install --id Gyan.FFmpeg -e             # ffmpeg（PATH 反映にシェル再起動が必要）
```

## 使い方

[videos.txt](videos.txt) に対象動画の URL を1行足して、パイプラインを回す。

```bash
.venv/Scripts/python.exe -m serifu.pipeline
```

済みの動画は自動でスキップされるので、追加した分だけが処理される
（1本あたり 30分の動画で約3分、100分の動画で約9分）。既存のセリフは残ったまま、
成果物は毎回 OCR 中間結果全体から作り直される（話者の名寄せをやり直すため）。

途中の段だけやり直したいとき:

```bash
.venv/Scripts/python.exe -m serifu.pipeline --from ocr
```

検出やしきい値を変えて全部やり直すとき:

```bash
.venv/Scripts/python.exe -m serifu.pipeline --from ocr --force
```

対象キャラを変えるときは [config.py](src/serifu/config.py) の `TARGET_CHARACTER`
を書き換える。

コマンドは Git Bash 前提。PowerShell でも同じだが、パス区切りは
`.\.venv\Scripts\python.exe` になる。

## パイプライン

| Step | モジュール | 中身 |
|---|---|---|
| 1 | [download.py](src/serifu/download.py) | yt-dlp で映像のみ DL（音声は使わない） |
| 2 | [extract_frames.py](src/serifu/extract_frames.py) | ffmpeg で 2.5fps のフレームを JPEG 出力 |
| 3 | [roi.py](src/serifu/roi.py) / [nametab.py](src/serifu/nametab.py) | 本文 ROI の切り出しと話者名タブの検出 |
| 4 | [ocr.py](src/serifu/ocr.py) | manga-ocr で ROI を読む |
| 5 | [dedupe.py](src/serifu/dedupe.py) | 文字送りの部分文字列を1発話に畳む |
| 6 | [speakers.py](src/serifu/speakers.py) / [build.py](src/serifu/build.py) | 話者名の名寄せと成果物出力 |

中間データは `data/` に段ごとに残るので、後段だけ作り直せる。実装の詳細（名前タブの
検出ロジック、OCR の枝刈り、話者名の名寄せ方針など）は [CLAUDE.md](CLAUDE.md) を
参照。

## 開発

```bash
.venv/Scripts/python.exe -m pytest tests -q
```

`scripts/` は ROI 決めや閾値の実測に使った調査用スクリプト。パイプライン本体からは
参照していないが、レイアウトの再調査が必要になったときの入口になる。

## 既知の限界

- 小さい仮名の判別が弱い（`やちよ`→`やちょ` など、一貫した誤読は名簿で多数派の
  綴りに束ねられる）
  - キャラ名のリストを予め作成しておく
  - manga-ocr 以外のOCRを試す
- 話者名が無い叫び吹き出しは話者不明のまま残る
  - 前後の話者から推定する
- 本文にも読み違いが残ることがある。下流で使うなら軽い校正を前提にすること
