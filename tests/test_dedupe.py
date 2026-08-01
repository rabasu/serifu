"""重複除去の振る舞いを固定するテスト。"""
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


def test_typing_animation_collapses_to_longest():
    out = dedupe.collapse(obs([
        (1, "灯花", "こん"),
        (2, "灯花", "こんに"),
        (3, "灯花", "こんにち"),
        (4, "灯花", "こんにちは"),
        (5, "灯花", "こんにちは"),
    ]))
    assert len(out) == 1
    assert out[0].text == "こんにちは"
    assert out[0].frames == 5


def test_speaker_change_splits():
    out = dedupe.collapse(obs([
        (1, "灯花", "そうだね"),
        (2, "ねむ", "そうだね"),
    ]))
    assert [u.speaker for u in out] == ["灯花", "ねむ"]


def test_blank_speaker_does_not_split():
    """名前タブを取り損ねたフレームで発話が割れないこと。"""
    out = dedupe.collapse(obs([
        (1, "ねむ", "整理する書物の"),
        (2, "", "整理する書物の数も多くて"),
        (3, "ねむ", "整理する書物の数も多くて疲労を招きやすい"),
    ]))
    assert len(out) == 1
    assert out[0].speaker == "ねむ"
    assert out[0].text == "整理する書物の数も多くて疲労を招きやすい"


def test_frame_gap_splits():
    """ウィンドウが消えた区間 (フレーム番号の飛び) は発話の切れ目。"""
    out = dedupe.collapse(obs([
        (1, "灯花", "またね"),
        (40, "灯花", "またね"),
    ]))
    assert len(out) == 2


def test_shrink_starts_new_utterance():
    out = dedupe.collapse(obs([
        (1, "灯花", "長いセリフをしゃべっている"),
        (2, "灯花", "つぎ"),
        (3, "灯花", "つぎのセリフ"),
    ]))
    assert [u.text for u in out] == ["長いセリフをしゃべっている", "つぎのセリフ"]


def test_same_length_variant_resolved_by_recency():
    """同字数のゆらぎは、後に出た読みを採る（描画が完成しているため）。"""
    out = dedupe.collapse(obs([
        (1, "灯花", "どこにぶつければ"),
        (2, "灯花", "とこにぶつければいいの"),
        (3, "灯花", "どこにぶつければいいの"),
        (4, "灯花", "どこにぶつければいいの"),
    ]))
    assert out[0].text == "どこにぶつければいいの"


def test_recent_reading_wins_over_long_held_one():
    """長く表示されていただけの読みより、後から出た読みを優先する。"""
    rows = [(f, "灯花", "冷たいトプンプンだよ") for f in range(1, 10)]
    rows += [(10, "灯花", "冷たい！プンプンだよ")]
    out = dedupe.collapse(obs(rows))
    assert out[0].text == "冷たい！プンプンだよ"


def test_ocr_wobble_keeps_one_utterance():
    out = dedupe.collapse(obs([
        (1, "灯花", "わたくしは天才"),
        (2, "灯花", "わたくしは天才だから"),
        (3, "灯花", "わたくしは天オだからねー"),
    ]))
    assert len(out) == 1


def test_roster_snaps_rare_misreads():
    names = ["御園かりん"] * 30 + ["ねむ"] * 20 + ["御園かりし", "御園かりん"]
    fixed, roster, changes = speakers.resolve(names)
    assert set(roster) == {"御園かりん", "ねむ"}
    assert changes.get("御園かりし") == "御園かりん"
    assert fixed.count("御園かりん") == 32


def test_two_char_names_are_never_snapped_on_one_matching_char():
    """月夜 と 月咲 は別人。灯を→灯花 と文字列上は見分けがつかないので、
    どちらも寄せない（誤統合より取りこぼしを選ぶ）。"""
    names = ["月咲"] * 30 + ["月夜"] * 2 + ["灯花"] * 30 + ["灯を"] * 2
    _, _, changes = speakers.resolve(names)
    assert "月夜" not in changes
    assert "灯を" not in changes


def test_roster_does_not_merge_distinct_characters():
    names = ["さな"] * 30 + ["ねむ"] * 30
    fixed, roster, changes = speakers.resolve(names)
    assert changes == {}
    assert sorted(roster) == ["さな", "ねむ"]


def test_target_matching_handles_surname():
    assert speakers.matches_target("灯花", "里見灯花", ("灯花",))
    assert speakers.matches_target("里見灯花", "里見灯花", ("灯花",))
    assert not speakers.matches_target("ねむ", "里見灯花", ("灯花",))
