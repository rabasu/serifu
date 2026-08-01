"""Step 5: 文字送りアニメで生じる部分文字列の連続を1発話にまとめる。

考え方
------
セリフは1文字ずつ表示されるので、連続フレームの OCR 結果は
``こん`` → ``こんに`` → ``こんにち`` → ``こんにちは`` と伸びていく。
そこで「話者が同じで、直前の文字列が現在の文字列の（ほぼ）先頭一致になっている」
限り同じ発話とみなし、その連続グループ内で最長の文字列を採用する。

OCR は途中で1文字誤認することがあるため、先頭一致は完全一致ではなく
類似度 (SequenceMatcher) で判定する。

発話の区切りになるのは次の3つ:
    - 文字列が伸びなくなった（＝次のセリフが打ち始められた）
    - 話者が変わった
    - フレーム番号が飛んだ（＝ウィンドウが消えた。OCR 側で非表示フレームは
      書き出していないので、番号の不連続がそのまま「間」を意味する）
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from serifu import speakers

# 伸長判定のゆるさ。1.0 だと OCR ゆらぎで発話が分断される
PREFIX_SIMILARITY = 0.82
# 話者名は表記ゆれが小さいので厳しめ
SPEAKER_SIMILARITY = 0.75
# これ以上フレームが飛んでいたら別の発話とみなす
MAX_FRAME_GAP = 2
# 描画途中の文字を誤読して独立した発話に見えてしまう断片の最大フレーム数。
# 2.5fps では本物のセリフは最低でも5フレーム程度表示されるので、
# 1〜2フレームしか出ていないものは文字送りの中間状態とみなす。
FRAGMENT_MAX_FRAMES = 2
FRAGMENT_MIN_PREFIX = 2

_SPACES = re.compile(r"[\s　]+")


def normalize(s: str) -> str:
    """比較用の正規化。全角/半角と空白のゆれを吸収する。"""
    if not s:
        return ""
    s = unicodedata.normalize("NFKC", s)
    s = _SPACES.sub("", s)
    return s.strip()


def similar(a: str, b: str) -> float:
    if not a and not b:
        return 1.0
    return SequenceMatcher(None, a, b).ratio()


def is_growth(prev: str, cur: str) -> bool:
    """prev が cur の途中経過（先頭部分）と見なせるか。"""
    p, c = normalize(prev), normalize(cur)
    if not p:
        return True
    if len(c) < len(p):
        # 縮むのは通常ありえない（＝別の発話）。ただし末尾1文字の欠落は許容
        return len(p) - len(c) <= 1 and similar(p, c) >= PREFIX_SIMILARITY
    return similar(p, c[: len(p)]) >= PREFIX_SIMILARITY


def same_speaker(prev: str, cur: str) -> bool:
    """空欄は「名前タブを取れなかった」だけなので区切りにしない。

    ``．．．`` のような記号だけの読みも中身が無いのと同じ扱いにする。
    これを本物の名前として比べると、話者が変わっていないのに発話が割れる。
    """
    p, c = speakers.clean(prev), speakers.clean(cur)
    if not p or not c:
        return True
    if p == c:
        return True
    return similar(p, c) >= SPEAKER_SIMILARITY


@dataclass
class Observation:
    """1フレーム分の OCR 結果。"""
    frame: int
    sec: float
    speaker: str
    text: str


@dataclass
class Utterance:
    speaker: str
    text: str
    start_frame: int
    end_frame: int
    start_sec: float
    end_sec: float
    frames: int = 0
    variants: list[str] = field(default_factory=list)


def _pick_text(run: list[Observation]) -> str:
    """グループ内の最長文字列を採る。同字数なら後に出たほうを採る。

    フレーム数の多いほうを採ってはいけない。OCR のスキップキャッシュにより
    1回の読み取り結果が静止フレームの数だけ複製されているため、フレーム数は
    「その絵が何秒表示されていたか」でしかなく、読みの確からしさではない。
    実データでは、ウィンドウが出きる前の状態が9フレーム続いたあとに
    正しい読みが1フレームだけ出る、という並びがあった
    (``冷たいトプンプン`` ×9 → ``冷たい！プンプン`` ×1)。
    描画が進むほど字形は完成に近づくので、同字数なら新しいほうを信じる。
    """
    seen = {o.text.strip(): i for i, o in enumerate(run) if o.text.strip()}
    if not seen:
        return ""
    return max(seen, key=lambda t: (len(normalize(t)), seen[t]))


def _pick_speaker(run: list[Observation]) -> str:
    """記号だけの読みを捨てたうえで、フレーム数の多い名前を採る。

    同数なら先に出たほうを採る。名前タブはセリフの表示と同時に出るので、
    後から背景に引っ張られて変わった読みより先頭側のほうが信用できる。
    """
    names = [speakers.clean(o.speaker) for o in run]
    counts = Counter(n for n in names if n)
    if not counts:
        return ""
    first = {n: i for i, n in reversed(list(enumerate(names))) if n}
    return max(counts, key=lambda s: (counts[s], -first[s]))


def collapse(observations: list[Observation]) -> list[Utterance]:
    """連続フレームの部分文字列群を発話単位に畳み込む。"""
    out: list[Utterance] = []
    run: list[Observation] = []

    def flush() -> None:
        if not run:
            return
        text = _pick_text(run)
        if not normalize(text):
            return
        out.append(Utterance(
            speaker=_pick_speaker(run),
            text=text,
            start_frame=run[0].frame,
            end_frame=run[-1].frame,
            start_sec=run[0].sec,
            end_sec=run[-1].sec,
            frames=len(run),
            variants=sorted({o.text.strip() for o in run if o.text.strip()}),
        ))

    for obs in observations:
        if not normalize(obs.text):
            flush()
            run = []
            continue
        if run:
            prev = run[-1]
            broke = (
                obs.frame - prev.frame > MAX_FRAME_GAP
                or not same_speaker(prev.speaker, obs.speaker)
                or not is_growth(prev.text, obs.text)
            )
            if broke:
                flush()
                run = []
        run.append(obs)
    flush()
    return merge_fragments(out)


def _common_prefix(a: str, b: str) -> int:
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def merge_fragments(utterances: list[Utterance]) -> list[Utterance]:
    """一瞬しか出ていない断片を、直後の発話に吸収する。

    描画途中の半端な字形を別の文字として読むと類似度が落ち、``collapse`` が
    そこで発話を割ってしまう（例: ``半数近くには、`` → ``半数近くが僕の読書だからね``）。
    ただしそういう断片は 1〜2 フレームしか存在せず、直後により長い文字列が
    同じ書き出しで続く、という形をしている。ここではその形だけを狙って畳む。
    """
    out: list[Utterance] = []
    for u in utterances:
        if out:
            prev = out[-1]
            prev_t, cur_t = normalize(prev.text), normalize(u.text)
            if (
                prev.frames <= FRAGMENT_MAX_FRAMES
                and u.start_frame - prev.end_frame <= MAX_FRAME_GAP
                and len(cur_t) > len(prev_t)
                and _common_prefix(prev_t, cur_t) >= FRAGMENT_MIN_PREFIX
                and same_speaker(prev.speaker, u.speaker)
            ):
                u.start_frame = prev.start_frame
                u.start_sec = prev.start_sec
                u.frames += prev.frames
                u.speaker = u.speaker or prev.speaker
                u.variants = sorted(set(u.variants) | set(prev.variants))
                out[-1] = u
                continue
        out.append(u)
    return out
