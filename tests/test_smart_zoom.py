from __future__ import annotations

import unittest

from tiktok_agent_tools.render.zoom import FocusObservation, ZoomFrame, plan_smart_zoom


class SmartZoomTests(unittest.TestCase):
    def test_landscape_zoom_window_has_vertical_aspect(self):
        frames = plan_smart_zoom(1920, 1080, [FocusObservation(0.0, 1400, 500)])
        self.assertEqual(len(frames), 1)
        frame = frames[0]
        self.assertAlmostEqual(frame.width / frame.height, 9 / 16, delta=0.002)
        self.assertGreater(frame.zoom, 1.0)
        self.assertLessEqual(frame.x + frame.width, 1920)
        self.assertLessEqual(frame.y + frame.height, 1080)

    def test_smoothing_limits_abrupt_target_jump(self):
        frames = plan_smart_zoom(
            1920, 1080,
            [FocusObservation(0.0, 300, 500), FocusObservation(1.0, 1600, 500)],
            smoothing=0.2,
        )
        centers = [f.x + f.width / 2 for f in frames]
        self.assertLess(centers[1] - centers[0], 300)
        self.assertGreater(centers[1], centers[0])

    def test_low_confidence_holds_previous_framing(self):
        frames = plan_smart_zoom(
            1920, 1080,
            [FocusObservation(0.0, 1200, 500), FocusObservation(1.0, 200, 200, confidence=0.1)],
        )
        self.assertEqual(frames[0].x, frames[1].x)
        self.assertEqual(frames[0].y, frames[1].y)
        self.assertEqual(frames[0].zoom, frames[1].zoom)

    def test_portrait_source_is_clamped_and_valid(self):
        frame = plan_smart_zoom(720, 1280, [FocusObservation(0.0, 700, 1200)])[0]
        self.assertGreaterEqual(frame.x, 0)
        self.assertGreaterEqual(frame.y, 0)
        self.assertLessEqual(frame.x + frame.width, 720)
        self.assertLessEqual(frame.y + frame.height, 1280)

    def test_timestamps_must_increase(self):
        with self.assertRaises(ValueError):
            plan_smart_zoom(1920, 1080, [
                FocusObservation(1.0, 500, 500),
                FocusObservation(1.0, 600, 500),
            ])

    def test_invalid_zoom_parameters_are_rejected(self):
        with self.assertRaises(ValueError):
            plan_smart_zoom(1920, 1080, [], max_zoom=4)
        with self.assertRaises(ValueError):
            plan_smart_zoom(1920, 1080, [], smoothing=0)


if __name__ == "__main__":
    unittest.main()
