"""話者名の正規化とゆらぎ補正.

名前欄は2〜6文字と短いので、1文字の誤認が致命的になる（``灯花`` → ``灯を`` など）。
一方で本物のキャラ名は作品を通して何度も出てくるので、

    「よく出てくる名前」を名簿とみなし、まれにしか出ない名前をそこへ寄せる

という方針で補正する。名簿は動画から自動で作るので、キャラ一覧を手で
用意しなくてよい。寄せるのは「候補が一意に決まる」ときだけにして、
別人同士（``さな`` と ``ねむ`` など）を混ぜないようにする。
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from difflib import SequenceMatcher

# 名簿に載せる最低出現回数
ROSTER_MIN_COUNT = 8
# 1文字の「名前」は OCR の切れ端なので名簿に入れない
ROSTER_MIN_LEN = 2
# 名簿内に残った同一キャラの表記ゆれ (例: かえで / かえて) を束ねる類似度。
# 別キャラ同士 (月夜/月咲=0.50, 灯花/灯を=0.50) を巻き込まない値にしてある
ROSTER_MERGE_RATIO = 0.62
# 寄せを許す最低類似度
SNAP_MIN_RATIO = 0.60
# 2位との差がこれ未満なら曖昧とみて寄せない（別人同士を混ぜないための保険）
SNAP_MARGIN = 0.12
# 一致文字がこれ未満なら寄せない。
# 2文字名は1文字違いでも別人でありうる（月夜 と 月咲 は別人、灯を は 灯花 の誤読）。
# 文字列だけでは区別できないので、証拠が足りないほうを寄せないという判断にする。
SNAP_MIN_MATCHES = 2

# OCR が拾いがちな装飾（タブ端の白い三角など）
_JUNK = re.compile(r"^[\s　．.,、。・「」『』【】\[\]（）()一ー_＿]+|[\s　．.,、。・「」『』【】\[\]（）()＿]+$")


def clean(name: str) -> str:
    if not name:
        return ""
    s = unicodedata.normalize("NFKC", name).strip()
    s = _JUNK.sub("", s)
    return s.strip()


# タブ端の飾りを1文字余分に取り込んだときに付く記号（アリナ → アリナー）
_TRAILING_MARKS = "ー一―‐-_＿ｰ"


def _is_trailing_mark_variant(name: str, other: str) -> bool:
    """other が name の末尾に記号だけ足した形か。"""
    return (
        len(other) > len(name)
        and other.startswith(name)
        and all(ch in _TRAILING_MARKS for ch in other[len(name):])
    )


def _matches(a: str, b: str) -> int:
    """一致した文字数。短い名前の寄せを許すかどうかの判断に使う。"""
    return sum(blk.size for blk in SequenceMatcher(None, a, b).get_matching_blocks())


def build_roster(names: list[str]) -> tuple[dict[str, int], dict[str, str]]:
    """出現回数から名簿を作り、名簿内の表記ゆれを束ねる。

    ``かえで`` を毎回 ``かえて`` と読むような系統的な誤認は、誤りのほうが
    多数派になり得る。頻度だけでは正解を選べないので、ここでは
    「同じ長さでよく似た名簿項目は同一人物」とみなして多いほうに寄せる。
    表記は多数派に倒れるため必ずしも正しい綴りとは限らない。
    """
    counts = Counter(clean(n) for n in names if clean(n))
    roster = {
        n: c for n, c in counts.items()
        if c >= ROSTER_MIN_COUNT and len(n) >= ROSTER_MIN_LEN
    }

    merged: dict[str, str] = {}
    for name in sorted(roster, key=lambda n: -roster[n]):
        if name in merged:
            continue
        for other in sorted(roster, key=lambda n: -roster[n]):
            if other == name or other in merged or roster[other] > roster[name]:
                continue
            if _is_trailing_mark_variant(name, other):
                merged[other] = name
                continue
            if len(other) != len(name):
                continue
            if (
                SequenceMatcher(None, name, other).ratio() >= ROSTER_MERGE_RATIO
                and _matches(name, other) >= SNAP_MIN_MATCHES
            ):
                merged[other] = name
    for dup, keep in merged.items():
        roster[keep] += roster.pop(dup)
    return roster, merged


def snap(name: str, roster: dict[str, int]) -> str:
    """名前を名簿の項目へ寄せる。寄せられなければ元の値をそのまま返す。"""
    n = clean(name)
    if not n or n in roster:
        return n

    scored = sorted(
        ((SequenceMatcher(None, n, r).ratio(), _matches(n, r), r) for r in roster),
        reverse=True,
    )
    if not scored:
        return n
    best_ratio, best_matches, best = scored[0]
    if best_ratio < SNAP_MIN_RATIO or best_matches < SNAP_MIN_MATCHES:
        return n
    if len(scored) > 1 and best_ratio - scored[1][0] < SNAP_MARGIN:
        return n
    return best


def resolve(names: list[str]) -> tuple[list[str], dict[str, int], dict[str, str]]:
    """名簿を作り、全件を寄せた結果と、寄せの対応表を返す。"""
    roster, merged = build_roster(names)
    mapping: dict[str, str] = dict(merged)
    fixed = []
    for raw in names:
        c = clean(raw)
        if c not in mapping:
            mapping[c] = snap(c, roster)
        fixed.append(mapping[c])
    changes = {k: v for k, v in mapping.items() if k != v and k}
    return fixed, roster, changes


_JOIN = re.compile(r"[&＆]")
_VOICE_SUFFIX = re.compile(r"の声$")


def _speaker_parts(name: str) -> list[str]:
    """話者名を「誰を指しているか」の単位に分解する。

    ``灯花&ねむ`` は2人、``灯花の声`` は姿が見えないだけの本人。
    """
    return [_VOICE_SUFFIX.sub("", p.strip()) for p in _JOIN.split(name) if p.strip()]


def matches_target(name: str, target: str, aliases: tuple[str, ...] = ()) -> bool:
    """対象キャラかどうか。

    完全一致のほか、姓が付いた表記（``里見灯花``）、姿の見えない発話（``灯花の声``）、
    合同表記（``灯花&ねむ``）も対象とする。

    包含は**後方一致に限る**。前方一致まで許すと ``灯花の父`` のような
    別人を巻き込む（実データで13発話を取り違えていた）。
    """
    n = clean(name)
    if not n:
        return False
    candidates = {c for c in (clean(target), *(clean(a) for a in aliases)) if len(c) >= 2}
    return any(
        part == c or part.endswith(c)
        for part in _speaker_parts(n)
        for c in candidates
    )
