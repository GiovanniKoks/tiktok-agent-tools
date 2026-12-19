import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.render_clip import main
from tiktok_agent_tools.render import RenderError, build_video_filter


CAPTIONS = "Dialogue: generated test captions\n"


class RenderCliSidecarTests(unittest.TestCase):
    def test_video_filter_uses_high_quality_scaling_and_square_pixels(self):
        video_filter = build_video_filter(1080, 1920)
        self.assertIn("flags=lanczos", video_filter)
        self.assertIn("setsar=1", video_filter)
        self.assertIn("crop=1080:1920", video_filter)

    def test_existing_sidecar_is_not_overwritten_without_flag(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "input.mp4"
            source.write_bytes(b"video")
            output = root / "clip.mp4"
            sidecar = root / "clip.ass"
            sidecar.write_text("keep this", encoding="utf-8")

            with patch("scripts.render_clip.render_clip") as render:
                result = main([
                    "--input", str(source), "--output", str(output),
                    "--start", "0", "--end", "2",
                    "--word-captions-json", str(root / "transcript.json"),
                ])

            self.assertEqual(result, 2)
            self.assertEqual(sidecar.read_text(encoding="utf-8"), "keep this")
            render.assert_not_called()

    def test_failed_render_preserves_existing_sidecar_and_cleans_temp_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "input.mp4"
            source.write_bytes(b"video")
            output = root / "clip.mp4"
            sidecar = root / "clip.ass"
            sidecar.write_text("old captions", encoding="utf-8")

            def fail_render(*args, **kwargs):
                temporary_captions = Path(kwargs["subtitles"])
                self.assertTrue(temporary_captions.is_file())
                self.assertEqual(temporary_captions.read_text(encoding="utf-8"), CAPTIONS)
                raise RenderError("simulated FFmpeg failure")

            with patch("scripts.render_clip.transcription_json_to_ass", return_value=CAPTIONS), patch(
                "scripts.render_clip.render_clip", side_effect=fail_render
            ):
                result = main([
                    "--input", str(source), "--output", str(output),
                    "--start", "0", "--end", "2",
                    "--word-captions-json", str(root / "transcript.json"),
                    "--overwrite",
                ])

            self.assertEqual(result, 2)
            self.assertEqual(sidecar.read_text(encoding="utf-8"), "old captions")
            self.assertEqual(list(root.glob(".clip.*.tmp.ass")), [])

    def test_successful_render_replaces_sidecar_after_render(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "input.mp4"
            source.write_bytes(b"video")
            output = root / "clip.mp4"
            sidecar = root / "clip.ass"
            sidecar.write_text("old captions", encoding="utf-8")

            def successful_render(*args, **kwargs):
                temporary_captions = Path(kwargs["subtitles"])
                self.assertTrue(temporary_captions.is_file())
                self.assertEqual(temporary_captions.read_text(encoding="utf-8"), CAPTIONS)
                return output

            with patch("scripts.render_clip.transcription_json_to_ass", return_value=CAPTIONS), patch(
                "scripts.render_clip.render_clip", side_effect=successful_render
            ):
                result = main([
                    "--input", str(source), "--output", str(output),
                    "--start", "0", "--end", "2",
                    "--word-captions-json", str(root / "transcript.json"),
                    "--overwrite",
                ])

            self.assertEqual(result, 0)
            self.assertEqual(sidecar.read_text(encoding="utf-8"), CAPTIONS)
            self.assertFalse(list(root.glob(".clip.*.tmp.ass")))


if __name__ == "__main__":
    unittest.main()
