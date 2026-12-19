import unittest

from tiktok_agent_tools.render.tracking import track_faces_in_video


class FaceTrackingTests(unittest.TestCase):
    def test_invalid_sampling_interval_is_rejected_before_opencv_load(self):
        with self.assertRaisesRegex(ValueError, "sample_interval"):
            track_faces_in_video("missing.mp4", "missing.onnx", sample_interval=0)

    def test_invalid_detection_interval_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "detect_every"):
            track_faces_in_video("missing.mp4", "missing.onnx", detect_every=0)

    def test_invalid_sample_limit_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "max_samples"):
            track_faces_in_video("missing.mp4", "missing.onnx", max_samples=0)


if __name__ == "__main__":
    unittest.main()
