import json
import tempfile
import unittest
from pathlib import Path

from tiktok_agent_tools.render.captions import transcription_json_to_ass, word_segments_to_ass


class WordCaptionTests(unittest.TestCase):
    def test_default_caption_style_uses_larger_font_and_higher_safe_margin(self):
        ass = word_segments_to_ass([])
        self.assertIn("Style: Default,Arial,72,", ass)
        self.assertIn(",70,70,560,1", ass)

    def test_word_karaoke_preserves_pauses_and_clip_relative_offsets(self):
        ass = word_segments_to_ass(
            [{"words": [
                {"start": 10.0, "end": 10.5, "text": "Hello"},
                {"start": 11.5, "end": 12.2, "text": "there"},
            ]}],
            clip_start=10.0, clip_end=12.0,
        )
        self.assertIn("Dialogue: 0,0:00:00.00,0:00:02.00", ass)
        self.assertIn(r"{\kt0}{\k50}Hello", ass)
        self.assertIn(r"{\kt150}{\k50}there", ass)

    def test_long_caption_is_split_into_readable_beats(self):
        words = [
            {"start": i * .35, "end": i * .35 + .25, "text": f"word{i}"}
            for i in range(12)
        ]
        ass = word_segments_to_ass([{"words": words}])
        dialogue = [line for line in ass.splitlines() if line.startswith("Dialogue:")]
        self.assertEqual(len(dialogue), 3)
        self.assertTrue(all(line.count(r"{\k") == 4 for line in dialogue[:2]))
        self.assertTrue(all(line.count(r"{\k") <= 5 for line in dialogue))

    def test_word_text_is_escaped_before_becoming_ass_markup(self):
        ass = word_segments_to_ass(
            [{"words": [{"start": 0.0, "end": 0.4, "text": r"{\an8}Hi"}]}]
        )
        self.assertIn(r"\{\\an8\}Hi", ass)

    def test_transcription_json_is_loaded_and_clipped_to_render_range(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            transcript_path = Path(temp_dir) / "transcript.json"
            transcript_path.write_text(json.dumps({"segments": [{"words": [
                {"start": 4.5, "end": 5.0, "text": "outside"},
                {"start": 5.0, "end": 5.4, "text": "Hello"},
                {"start": 5.6, "end": 6.0, "text": "there"},
                {"start": 6.1, "end": 6.5, "text": "later"},
            ]}]}), encoding="utf-8")
            ass = transcription_json_to_ass(transcript_path, clip_start=5.0, clip_end=6.0)
        self.assertIn(r"{\kt0}{\k40}Hello", ass)
        self.assertIn(r"{\kt60}{\k40}there", ass)
        self.assertNotIn("outside", ass)
        self.assertNotIn("later", ass)
        self.assertIn("Dialogue: 0,0:00:00.00,0:00:01.00", ass)

    def test_invalid_transcription_json_shape_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            transcript_path = Path(temp_dir) / "transcript.json"
            transcript_path.write_text('{"text": "missing segments"}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "segments"):
                transcription_json_to_ass(transcript_path, clip_start=0.0, clip_end=2.0)

    def test_overlapping_word_timestamps_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "must not overlap"):
            word_segments_to_ass([{"words": [
                {"start": 0.0, "end": 0.8, "text": "first"},
                {"start": 0.7, "end": 1.0, "text": "second"},
            ]}])

    def test_invalid_words_are_skipped_and_empty_input_has_no_dialogue(self):
        ass = word_segments_to_ass([{"words": [
            {"start": 1.0, "end": 1.0, "text": "zero"},
            {"start": 2.0, "end": 2.5, "text": "valid"},
        ]}])
        self.assertIn("valid", ass)
        self.assertNotIn("zero", ass)
        self.assertIn("Dialogue:", ass)
        self.assertNotIn("Dialogue:", word_segments_to_ass([{"words": []}]))


if __name__ == "__main__":
    unittest.main()
