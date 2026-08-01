"""断片吸収と名簿の統合まわり。"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from serifu import dedupe, speakers  # noqa: E402


def obs(rows):
    return [
        dedupe.Observation(frame=f, sec=f / 2.5, speaker=s, text=t)
        for f, s, t in rows
    ]


def test_misread_midtyping_fragment_is_absorbed():
    """描画途中の誤読で割れた断片が直後の発話に吸収されること。"""
    rows = [(1, "ねむ", "半数近くには、")]
    rows += [(f, "ねむ", "半数近くが僕の読書だからね") for f in range(2, 10)]
    out = dedupe.collapse(obs(rows))
    assert [u.text for u in out] == ["半数近くが僕の読書だからね"]
    assert out[0].start_frame == 1


def test_long_held_line_is_not_absorbed():
    """しっかり表示されていた短いセリフは吸収されない。"""
    rows = [(f, "灯花", "それに、こういうのは") for f in range(1, 9)]
    rows += [(f, "灯花", "それに、この格好は？変身してる？") for f in range(9, 18)]
    out = dedupe.collapse(obs(rows))
    assert len(out) == 2


def test_unrelated_fragment_is_kept():
    """書き出しが違う断片は別発話として残す。"""
    rows = [(1, "-", "これは、")]
    rows += [(f, "-", "それは、ちがう") for f in range(2, 10)]
    out = dedupe.collapse(obs(rows))
    assert len(out) == 2


def test_roster_merges_systematic_misreading():
    """誤読のほうが多数派でも同一人物として束ねること。"""
    names = ["かえて"] * 21 + ["かえで"] * 4 + ["ねむ"] * 30
    fixed, roster, _ = speakers.resolve(names)
    assert sorted(roster) == ["かえて", "ねむ"]
    assert fixed.count("かえて") == 25


def test_punctuation_only_speaker_does_not_split():
    """名前欄が `．．．` と読まれても話者交代とみなさないこと。

    実データで `ベテランさん冷たい！プンプンだよ！？` が
    灯花 / ．．． / ん の3つに割れ、対象キャラから漏れていた。
    """
    rows = [(1, "灯花", "ペテランさん冷た")]
    rows += [(f, "．．．", "ペテランさん冷たいトプンプンだよ！？") for f in range(2, 11)]
    rows += [(11, "ん", "ペテランさん冷たい！プンプンだよ！？")]
    out = dedupe.collapse(obs(rows))
    assert len(out) == 1
    assert out[0].speaker == "灯花"
    assert out[0].text == "ペテランさん冷たい！プンプンだよ！？"


def test_roster_merges_trailing_decoration():
    """タブ端の飾りを1文字拾った アリナー を アリナ に束ねること。"""
    names = ["アリナ"] * 53 + ["アリナー"] * 11 + ["ねむ"] * 30
    fixed, roster, changes = speakers.resolve(names)
    assert set(roster) == {"アリナ", "ねむ"}
    assert changes.get("アリナー") == "アリナ"
    assert fixed.count("アリナ") == 64


def test_roster_keeps_real_names_ending_in_choon():
    """末尾が長音の別名を巻き込まないこと（前方一致が条件）。"""
    names = ["レナ"] * 30 + ["ルー"] * 20
    _, roster, changes = speakers.resolve(names)
    assert sorted(roster) == ["ルー", "レナ"]
    assert changes == {}


def test_roster_rejects_single_character_junk():
    names = ["え"] * 12 + ["灯花"] * 30
    _, roster, _ = speakers.resolve(names)
    assert sorted(roster) == ["灯花"]


def test_roster_keeps_similar_but_distinct_names():
    names = ["月夜"] * 20 + ["月咲"] * 27
    _, roster, changes = speakers.resolve(names)
    assert sorted(roster) == ["月咲", "月夜"]
    assert changes == {}


def test_prefix_junk_on_name_snaps_back():
    names = ["御園かりん"] * 54 + ["いや、御園かりん", "今日は、御園かりん"]
    fixed, _, changes = speakers.resolve(names)
    assert changes.get("いや、御園かりん") == "御園かりん"
    assert fixed.count("御園かりん") == 56


def test_voice_off_variant_counts_for_target():
    assert speakers.matches_target("灯花の声", "里見灯花", ("灯花",))
    assert speakers.matches_target("灯花&ねむ", "里見灯花", ("灯花",))
    assert speakers.matches_target("灯花＆ねむ", "里見灯花", ("灯花",))


def test_relative_is_not_the_target():
    """`灯花の父` は別人。前方一致で巻き込まないこと。"""
    assert not speakers.matches_target("灯花の父", "里見灯花", ("灯花",))
    assert not speakers.matches_target("灯花の母", "里見灯花", ("灯花",))
    assert speakers.matches_target("里見灯花", "里見灯花", ("灯花",))


def test_single_character_fragment_is_not_the_target():
    """`灯` のような切れ端を対象キャラに数えないこと。"""
    assert not speakers.matches_target("灯", "里見灯花", ("灯花", "灯を"))
    assert not speakers.matches_target("花", "里見灯花", ("灯花", "灯を"))
    assert speakers.matches_target("灯を", "里見灯花", ("灯花", "灯を"))
