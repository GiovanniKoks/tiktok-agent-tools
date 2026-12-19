from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tiktok_agent_tools.render.faces import (
    DetectedFace,
    FaceDetectionUnavailable,
    detect_faces,
    plan_vertical_crop,
)


class FaceFramingTests(unittest.TestCase):
    def test_landscape_crop_centers_on_highest_confidence_face(self):
        faces = [
            DetectedFace(100, 100, 80, 100, 0.7),
            DetectedFace(700, 120, 100, 120, 0.95),
        ]
        crop = plan_vertical_crop(1920, 1080, faces)
        self.assertEqual(crop.height, 1080)
        self.assertEqual(crop.width, 608)
        self.assertAlmostEqual(crop.x + crop.width / 2, 750, delta=1)
        self.assertLessEqual(crop.x + crop.width, 1920)

    def test_crop_is_clamped_at_frame_edges(self):
        crop = plan_vertical_crop(1920, 1080, [DetectedFace(0, 0, 80, 100, 0.9)])
        self.assertEqual(crop.x, 0)
        self.assertEqual(crop.y, 0)

    def test_portrait_source_uses_full_width_and_vertical_crop(self):
        crop = plan_vertical_crop(720, 1600, [DetectedFace(300, 1200, 80, 100, 0.9)])
        self.assertEqual(crop.x, 0)
        self.assertEqual(crop.width, 720)
        self.assertEqual(crop.height, 1280)
        self.assertEqual(crop.y, 320)

    def test_invalid_crop_inputs_are_rejected(self):
        with self.assertRaises(ValueError):
            plan_vertical_crop(0, 1080, [DetectedFace(1, 1, 10, 10, 0.9)])
        with self.assertRaises(ValueError):
            plan_vertical_crop(1920, 1080, [])

    def test_detector_maps_yunet_rows(self):
        with tempfile.TemporaryDirectory() as td:
            model = Path(td) / "yunet.onnx"
            model.write_bytes(b"model")
            fake_detector = SimpleNamespace(detect=lambda frame: (1, [[10, 20, 30, 40, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0.93]]))
            fake_cv2 = SimpleNamespace(FaceDetectorYN_create=lambda *args: fake_detector)
            frame = SimpleNamespace(shape=(480, 640, 3))
            with patch.dict(sys.modules, {"cv2": fake_cv2}):
                result = detect_faces(frame, model)
            self.assertEqual(result, [DetectedFace(10, 20, 30, 40, 0.93)])

    def test_no_faces_returns_empty_list(self):
        with tempfile.TemporaryDirectory() as td:
            model = Path(td) / "yunet.onnx"
            model.write_bytes(b"model")
            fake_detector = SimpleNamespace(detect=lambda frame: (1, None))
            fake_cv2 = SimpleNamespace(FaceDetectorYN_create=lambda *args: fake_detector)
            with patch.dict(sys.modules, {"cv2": fake_cv2}):
                self.assertEqual(detect_faces(SimpleNamespace(shape=(480, 640, 3)), model), [])

    def test_missing_optional_dependency_has_install_hint(self):
        with tempfile.TemporaryDirectory() as td:
            model = Path(td) / "yunet.onnx"
            model.write_bytes(b"model")
            with patch.dict(sys.modules, {"cv2": None}):
                with self.assertRaisesRegex(FaceDetectionUnavailable, "requirements-face"):
                    detect_faces(SimpleNamespace(shape=(480, 640, 3)), model)


if __name__ == "__main__":
    unittest.main()
