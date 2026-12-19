from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tiktok_agent_tools.qa import QAUnavailable, inspect_clip


class ClipQATests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.video = Path(self.temp.name) / "clip.mp4"
        self.video.write_bytes(b"video")

    def tearDown(self):
        self.temp.cleanup()

    def probe(self, payload):
        return patch("tiktok_agent_tools.qa.clip.shutil.which", return_value="/usr/bin/ffprobe"), patch(
            "tiktok_agent_tools.qa.clip.subprocess.run",
            return_value=SimpleNamespace(stdout=json.dumps(payload), stderr=""),
        )

    def test_valid_vertical_h264_aac_clip_passes(self):
        payload = {"streams": [{"codec_type": "video", "codec_name": "h264", "width": 1080, "height": 1920},
                               {"codec_type": "audio", "codec_name": "aac"}], "format": {"duration": "15.2"}}
        which, run = self.probe(payload)
        with which, run:
            report = inspect_clip(self.video, expected_duration=15, require_audio=True)
        self.assertTrue(report.passed)
        self.assertEqual(report.duration, 15.2)
        self.assertEqual(report.issues, ())

    def test_wrong_dimensions_and_missing_audio_are_reported(self):
        payload = {"streams": [{"codec_type": "video", "codec_name": "h264", "width": 1920, "height": 1080}], "format": {"duration": "8"}}
        which, run = self.probe(payload)
        with which, run:
            report = inspect_clip(self.video, require_audio=True)
        self.assertFalse(report.passed)
        self.assertEqual({issue.code for issue in report.issues}, {"wrong_dimensions", "missing_audio"})

    def test_invalid_duration_and_codec_are_reported(self):
        payload = {"streams": [{"codec_type": "video", "codec_name": "vp9", "width": 1080, "height": 1920}], "format": {"duration": "nan"}}
        which, run = self.probe(payload)
        with which, run:
            report = inspect_clip(self.video)
        self.assertEqual({issue.code for issue in report.issues}, {"unexpected_video_codec", "invalid_duration"})

    def test_missing_ffprobe_is_clear(self):
        with patch("tiktok_agent_tools.qa.clip.shutil.which", return_value=None):
            with self.assertRaisesRegex(QAUnavailable, "ffprobe"):
                inspect_clip(self.video)

    def test_expected_duration_validation(self):
        with self.assertRaises(ValueError):
            inspect_clip(self.video, expected_duration=float("inf"))

    def test_non_object_json_is_reported_as_unavailable(self):
        which, run = self.probe(["not", "an", "object"])
        with which, run:
            with self.assertRaisesRegex(QAUnavailable, "expected an object"):
                inspect_clip(self.video)

    def test_invalid_stream_entry_is_reported_as_unavailable(self):
        which, run = self.probe({"streams": ["invalid"], "format": {"duration": "5"}})
        with which, run:
            with self.assertRaisesRegex(QAUnavailable, "stream entry"):
                inspect_clip(self.video)

    def test_ffprobe_os_error_is_reported_as_unavailable(self):
        with patch("tiktok_agent_tools.qa.clip.shutil.which", return_value="/usr/bin/ffprobe"), patch(
            "tiktok_agent_tools.qa.clip.subprocess.run", side_effect=OSError("executable disappeared")
        ):
            with self.assertRaisesRegex(QAUnavailable, "executable disappeared"):
                inspect_clip(self.video)


if __name__ == "__main__":
    unittest.main()
