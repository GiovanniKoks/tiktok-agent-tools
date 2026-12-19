import pytest

from tiktok_agent_tools.render.captions import word_segments_to_ass


def test_word_karaoke_preserves_pauses_and_clip_relative_offsets():
    ass = word_segments_to_ass(
        [{
            "words": [
                {"start": 10.0, "end": 10.5, "text": "Hello"},
                {"start": 11.5, "end": 12.2, "text": "there"},
            ]
        }],
        clip_start=10.0,
        clip_end=12.0,
    )

    assert "Dialogue: 0,0:00:00.00,0:00:02.00" in ass
    assert r"{\kt0}{\k50}Hello" in ass
    assert r"{\kt150}{\k50}there" in ass


def test_word_text_is_escaped_before_becoming_ass_markup():
    ass = word_segments_to_ass(
        [{"words": [{"start": 0.0, "end": 0.4, "text": "{\\an8}Hi"}]}]
    )

    assert r"\{\\\\an8\}Hi" in ass


def test_overlapping_word_timestamps_are_rejected():
    with pytest.raises(ValueError, match="must not overlap"):
        word_segments_to_ass(
            [{
                "words": [
                    {"start": 0.0, "end": 0.8, "text": "first"},
                    {"start": 0.7, "end": 1.0, "text": "second"},
                ]
            }]
        )


def test_invalid_words_are_skipped_and_empty_input_has_no_dialogue():
    ass = word_segments_to_ass(
        [{"words": [
            {"start": 1.0, "end": 1.0, "text": "zero"},
            {"start": 2.0, "end": 2.5, "text": "valid"},
        ]}]
    )

    assert "valid" in ass
    assert "zero" not in ass
    assert "Dialogue:" in ass
    assert "Dialogue:" not in word_segments_to_ass([{"words": []}])
