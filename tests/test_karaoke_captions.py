from __future__ import annotations

import unittest

from tiktok_agent_tools.render.captions import word_segments_to_ass


class KaraokeCaptionTests(unittest.TestCase):
    def test_word_times_are_clipped_and_shifted_to_clip_timeline(self):
        result = word_segments_to_ass([
            {"words": [
                {"start": 9.5, "end": 10.4, "text": " Hello"},
                {"start": 10.4, "end": 11.0, "text": "world!"},
                {"start": 11.0, "end": 12.0, "text": "outside"},
            ]}
        ], clip_start=10, clip_end=11)
        self.assertIn("Dialogue: 0,0:00:00.00,0:00:01.00", result)
        self.assertIn(r"{\k40}Hello", result)
        self.assertIn(r"{\k60}world!", result)
        self.assertNotIn("outside", result)

    def test_segments_without_word_times_are_not_given_fake_timings(self):
        result = word_segments_to_ass([{"start": 0, "end": 3, "text": "fallback"}])
        self.assertNotIn("Dialogue:", result)

    def test_overlapping_words_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "overlap"):
            word_segments_to_ass([{"words": [
                {"start": 0, "end": 1, "text": "one"},
                {"start": 0.9, "end": 1.5, "text": "two"},
            ]}])

    def test_font_name_rejects_ass_delimiters_and_newlines(self):
        for font_name in ("Arial,Injected", "Arial\\nInjected", "Arial\\rInjected"):
            with self.subTest(font_name=font_name), self.assertRaises(ValueError):
                word_segments_to_ass([], font_name=font_name)

    def test_non_finite_clip_end_is_rejected(self):
        with self.assertRaises(ValueError):
            word_segments_to_ass([], clip_start=0, clip_end=float("nan"))


if __name__ == "__main__":
    unittest.main()
