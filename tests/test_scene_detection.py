from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tiktok_agent_tools.render.scenes import SceneDetectionUnavailable, detect_scenes


class SceneDetectionTests(unittest.TestCase):
    def test_maps_detected_scenes_to_seconds(self):
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "video.mp4"
            source.write_bytes(b"video")
            fake_module = SimpleNamespace(
                ContentDetector=lambda **kwargs: kwargs,
                detect=lambda path, detector: [
                    (SimpleNamespace(get_seconds=lambda: 0.0), SimpleNamespace(get_seconds=lambda: 2.5)),
                    (SimpleNamespace(get_seconds=lambda: 2.5), SimpleNamespace(get_seconds=lambda: 5.0)),
                ],
            )
            with patch.dict(sys.modules, {"scenedetect": fake_module}):
                result = detect_scenes(source)
            self.assertEqual([item.to_dict() for item in result], [
                {"start": 0.0, "end": 2.5, "duration": 2.5},
                {"start": 2.5, "end": 5.0, "duration": 2.5},
            ])

    def test_missing_optional_dependency_has_install_hint(self):
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "video.mp4"
            source.write_bytes(b"video")
            with patch.dict(sys.modules, {"scenedetect": None}):
                with self.assertRaisesRegex(SceneDetectionUnavailable, "scenedetect-headless"):
                    detect_scenes(source)

    def test_invalid_detector_settings_are_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "video.mp4"
            source.write_bytes(b"video")
            for kwargs in ({"threshold": float("nan")}, {"threshold": 0}, {"min_scene_len": 0}, {"min_scene_len": True}):
                with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                    detect_scenes(source, **kwargs)


if __name__ == "__main__":
    unittest.main()
