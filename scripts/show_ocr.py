"""OCR 結果 (jsonl) の状態変化だけを抜き出して眺める。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

src = Path(sys.argv[1])
out = Path(sys.argv[2]) if len(sys.argv) > 2 else None
lines = []
prev = None
for raw in src.open(encoding="utf-8"):
    r = json.loads(raw)
    key = (r["speaker"], r["text"])
    if key != prev:
        lines.append(f"{r['sec']:8.1f}  [{r['speaker'] or '-':6s}] {r['text']}")
        prev = key
body = "\n".join(lines)
if out:
    out.write_text(body, encoding="utf-8")
    print(f"{len(lines)} state changes -> {out}")
else:
    print(body)
