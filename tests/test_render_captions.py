import unittest

from tiktok_agent_tools.render.captions import word_segments_to_ass


class WordCaptionTests(unittest.TestCase):
    def test_word_karaoke_preserves_pauses_and_clip_relative_offsets(self):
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

        self.assertIn("Dialogue: 0,0:00:00.00,0:00:02.00", ass)
        self.assertIn(r"{\\kt0}{\\k50}Hello", ass)
        self.assertIn(r"{\\kt150}{\\k50}there", ass)

    def test_word_text_is_escaped_before_becoming_ass_markup(self):
        ass = word_segments_to_ass(
            [{"words": [{"start": 0.0, "end": 0.4, "text": "{\\\\an8}Hi"}]}]
        )

        self.assertIn(r"\\{\\\\\\\\an8\\}Hi", ass)

    def test_overlapping_word_timestamps_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "must not overlap"):
            word_segments_to_ass(
                [{
                    "words": [
                        {"start": 0.0, "end": 0.8, "text": "first"},
                        {"start": 0.7, "end": 1.0, "text": "second"},
                    ]
                }]
            )

    def test_invalid_words_are_skipped_and_empty_input_has_no_dialogue(self):
        ass = word_segments_to_ass(
            [{"words": [
                {"start": 1.0, "end": 1.0, "text": "zero"},
                {"start": 2.0, "end": 2.5, "text": "valid"},
            ]}]
        )

        self.assertIn("valid", ass)
        self.assertNotIn("zero", ass)
        self.assertIn("Dialogue:", ass)
        self.assertNotIn("Dialogue:", word_segments_to_ass([{"words": []}]))


if __name__ == "__main__":
    unittest.main()
