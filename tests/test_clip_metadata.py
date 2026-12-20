import unittest

from tiktok_agent_tools.clip_finder.metadata import build_clip_metadata


class ClipMetadataTests(unittest.TestCase):
    def test_english_metadata_is_extractive_and_bounded(self):
        title, summary, confidence = build_clip_metadata(
            "Kai Cenat picks a new watch. The price surprises everyone.", "en"
        )
        self.assertEqual(title, "Kai Cenat picks a new watch")
        self.assertEqual(summary, "Kai Cenat picks a new watch.")
        self.assertEqual(confidence, "medium")

    def test_non_english_title_preserves_source_language_without_translation(self):
        title, summary, confidence = build_clip_metadata("Kai wybiera nowy zegarek.", "pl")
        self.assertEqual(title, "Kai wybiera nowy zegarek")
        self.assertEqual(summary, "Kai wybiera nowy zegarek.")
        self.assertEqual(confidence, "low")

    def test_unicode_words_are_preserved_in_titles(self):
        title, summary, confidence = build_clip_metadata(
            "Zażółć gęślą jaźń — to naprawdę działa.", "pl"
        )
        self.assertEqual(title, "Zażółć gęślą jaźń to naprawdę działa")
        self.assertEqual(summary, "Zażółć gęślą jaźń — to naprawdę działa.")
        self.assertEqual(confidence, "low")

    def test_empty_transcript_is_safe(self):
        self.assertEqual(
            build_clip_metadata("", "en"),
            ("Clip highlight", "No transcript available.", "low"),
        )

    def test_long_english_metadata_respects_limits_without_cutting_words(self):
        transcript = (
            "A streamer unexpectedly discovers an incredibly rare collectible "
            "during a live broadcast and everyone watching reacts with surprise. "
            "The clip continues."
        )
        title, summary, confidence = build_clip_metadata(transcript, "en-US")
        self.assertLessEqual(len(title), 72)
        self.assertLessEqual(len(summary), 220)
        self.assertFalse(title.endswith(" "))
        self.assertFalse(summary.endswith(" "))
        self.assertEqual(confidence, "medium")

    def test_non_english_summary_is_bounded_without_translation(self):
        transcript = " ".join(["To jest dłuższy polski opis materiału."] * 12)
        title, summary, confidence = build_clip_metadata(transcript, "pl")
        self.assertEqual(title, "To jest dłuższy polski opis materiału")
        self.assertLessEqual(len(summary), 220)
        self.assertEqual(confidence, "low")


if __name__ == "__main__":
    unittest.main()
