from tiktok_agent_tools.clip_finder.metadata import build_clip_metadata


def test_english_metadata_is_extractive_and_bounded():
    title, summary, confidence = build_clip_metadata(
        "Kai Cenat picks a new watch. The price surprises everyone.", "en"
    )
    assert title == "Kai Cenat picks a new watch"
    assert summary == "Kai Cenat picks a new watch."
    assert confidence == "medium"


def test_non_english_metadata_does_not_fake_translation():
    title, summary, confidence = build_clip_metadata("Kai wybiera nowy zegarek.", "pl")
    assert title == "Clip highlight"
    assert summary == "Kai wybiera nowy zegarek."
    assert confidence == "low"


def test_empty_transcript_is_safe():
    assert build_clip_metadata("", "en") == (
        "Clip highlight", "No transcript available.", "low"
    )


def test_long_english_metadata_respects_limits_without_cutting_words():
    transcript = (
        "A streamer unexpectedly discovers an incredibly rare collectible "
        "during a live broadcast and everyone watching reacts with surprise. "
        "The clip continues."
    )
    title, summary, confidence = build_clip_metadata(transcript, "en-US")
    assert len(title) <= 72
    assert len(summary) <= 220
    assert not title.endswith(" ")
    assert not summary.endswith(" ")
    assert confidence == "medium"


def test_non_english_summary_is_bounded_without_translation():
    transcript = " ".join(["To jest dłuższy polski opis materiału"] * 12)
    title, summary, confidence = build_clip_metadata(transcript, "pl")
    assert title == "Clip highlight"
    assert len(summary) <= 220
    assert confidence == "low"
