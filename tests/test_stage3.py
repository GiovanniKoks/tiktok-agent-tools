from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tiktok_agent_tools.render import RenderError, build_video_filter, render_clip


class RenderTests(unittest.TestCase):
    def test_vertical_filter_scales_then_center_crops(self):
        value = build_video_filter()
        self.assertIn("scale=1080:1920:", value)
        self.assertIn("force_original_aspect_ratio=increase", value)
        self.assertIn("flags=lanczos", value)
        self.assertIn("setsar=1", value)
        self.assertIn("crop=1080:1920", value)

    def test_dimensions_must_be_positive_even_numbers(self):
        for width, height in ((0, 1920), (1081, 1920), (1080, -2)):
            with self.subTest(width=width, height=height), self.assertRaises(ValueError):
                build_video_filter(width, height)

    def test_render_builds_ffmpeg_command_and_creates_output(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "source.mp4"
            output = root / "out" / "clip.mp4"
            source.write_bytes(b"source")
            def fake_run(command, **kwargs):
                Path(command[-1]).write_bytes(b"rendered")
            with patch("tiktok_agent_tools.render.ffmpeg.shutil.which", return_value="/usr/bin/ffmpeg"), \
                 patch("tiktok_agent_tools.render.ffmpeg.subprocess.run", side_effect=fake_run) as run:
                result = render_clip(source, output, 12.5, 32.5)
            self.assertEqual(result, output)
            command = run.call_args.args[0]
            self.assertIn("-ss", command)
            self.assertIn("12.500", command)
            self.assertIn("-t", command)
            self.assertIn("20.000", command)
            self.assertIn("libx264", command)
            self.assertTrue(output.is_file())

    def test_existing_output_is_not_overwritten_by_default(self):
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "source.mp4"
            output = Path(td) / "clip.mp4"
            source.write_bytes(b"source")
            output.write_bytes(b"old")
            with patch("tiktok_agent_tools.render.ffmpeg.shutil.which", return_value="ffmpeg"):
                with self.assertRaises(FileExistsError):
                    render_clip(source, output, 0, 5)
            self.assertEqual(output.read_bytes(), b"old")

    def test_missing_ffmpeg_is_reported_clearly(self):
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "source.mp4"
            source.write_bytes(b"source")
            with patch("tiktok_agent_tools.render.ffmpeg.shutil.which", return_value=None):
                with self.assertRaisesRegex(RenderError, "not found"):
                    render_clip(source, Path(td) / "clip.mp4", 0, 5)

    def test_non_finite_ranges_and_unknown_presets_are_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "source.mp4"
            source.write_bytes(b"source")
            with self.assertRaises(ValueError):
                render_clip(source, Path(td) / "nan.mp4", float("nan"), 5)
            with self.assertRaises(ValueError):
                render_clip(source, Path(td) / "preset.mp4", 0, 5, preset="not-a-preset")

    def test_invalid_range_is_rejected_before_ffmpeg(self):
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "source.mp4"
            source.write_bytes(b"source")
            with self.assertRaises(ValueError):
                render_clip(source, Path(td) / "clip.mp4", 5, 5)


    def test_default_export_uses_cpu_h264_and_compatible_mp4_settings(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "source.mp4"
            output = root / "clip.mp4"
            source.write_bytes(b"source")

            def fake_run(command, **kwargs):
                Path(command[-1]).write_bytes(b"rendered")

            with (
                patch("tiktok_agent_tools.render.ffmpeg.shutil.which", return_value="ffmpeg"),
                patch("tiktok_agent_tools.render.ffmpeg.subprocess.run", side_effect=fake_run) as run,
            ):
                render_clip(source, output, 0, 5)

            command = run.call_args.args[0]
            pairs = {command[index]: command[index + 1]
                     for index in range(len(command) - 1)
                     if command[index].startswith("-")}
            self.assertEqual(pairs["-c:v"], "libx264")
            self.assertEqual(pairs["-preset"], "medium")
            self.assertEqual(pairs["-crf"], "18")
            self.assertEqual(pairs["-pix_fmt"], "yuv420p")
            self.assertEqual(pairs["-c:a"], "aac")
            self.assertEqual(pairs["-b:a"], "160k")
            self.assertEqual(pairs["-movflags"], "+faststart")
            self.assertIn("0:a?", command)
            self.assertNotIn("h264_nvenc", command)
            self.assertNotIn("hevc_nvenc", command)



if __name__ == "__main__":
    unittest.main()
