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
