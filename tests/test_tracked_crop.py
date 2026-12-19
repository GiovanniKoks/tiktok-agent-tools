from __future__ import annotations

import unittest
from unittest.mock import patch

from tiktok_agent_tools.render.tracked_crop import build_tracked_crop_filter
from tiktok_agent_tools.render.zoom import FocusObservation


class TrackedCropFilterTests(unittest.TestCase):
    @patch("tiktok_agent_tools.render.tracked_crop.probe_video_size", return_value=(1920, 1080))
    def test_builds_time_varying_vertical_crop(self, _probe):
        observations = [
            FocusObservation(1.0, 400, 500, confidence=0.9),
            FocusObservation(2.0, 1400, 500, confidence=0.9),
            FocusObservation(3.0, 1500, 520, confidence=0.9),
        ]
        result = build_tracked_crop_filter(
            "video.mp4", observations, clip_start=1.0, clip_end=3.5,
        )
        self.assertTrue(result.startswith("crop="))
        self.assertIn("eval=frame", result)
        self.assertIn("if(lt(t,1.000)", result)
        self.assertIn(":x='", result)
        self.assertIn(":y='", result)

    @patch("tiktok_agent_tools.render.tracked_crop.probe_video_size", return_value=(1920, 1080))
    def test_no_observations_for_clip_is_rejected(self, _probe):
        with self.assertRaisesRegex(ValueError, "overlap"):
            build_tracked_crop_filter(
                "video.mp4", [FocusObservation(1.0, 100, 100)],
                clip_start=5.0, clip_end=8.0,
            )


if __name__ == "__main__":
    unittest.main()
