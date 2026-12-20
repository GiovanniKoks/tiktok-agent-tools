from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from scripts.download_face_model import download_model


class DownloadFaceModelTests(unittest.TestCase):
    def test_existing_valid_model_is_reused(self):
        payload = b"x" * 128
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "model.onnx"
            with patch("scripts.download_face_model.MODEL_SIZE", len(payload)), patch(
                "scripts.download_face_model.MODEL_SHA256", hashlib.sha256(payload).hexdigest()
            ):
                target.write_bytes(payload)
                self.assertEqual(download_model(target), target.resolve())
                self.assertEqual(target.read_bytes(), payload)

    def test_bad_download_does_not_replace_existing_file(self):
        payload = b"bad model"
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "model.onnx"
            target.write_bytes(b"keep me")
            response = MagicMock()
            response.read.side_effect = [payload, b""]
            response.__enter__.return_value = response
            with patch("scripts.download_face_model.MODEL_SIZE", len(payload)), patch(
                "scripts.download_face_model.MODEL_SHA256", "0" * 64
            ), patch("scripts.download_face_model.urlopen", return_value=response):
                with self.assertRaisesRegex(RuntimeError, "SHA-256 mismatch"):
                    download_model(target)
            self.assertEqual(target.read_bytes(), b"keep me")


if __name__ == "__main__":
    unittest.main()
