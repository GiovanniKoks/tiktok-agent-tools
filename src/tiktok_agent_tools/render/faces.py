from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
from typing import Any, Iterable


class FaceDetectionUnavailable(RuntimeError):
    """Raised when the optional OpenCV face detector is not installed."""


@dataclass(frozen=True)
class DetectedFace:
    x: float
    y: float
    width: float
    height: float
    score: float

    @property
    def center_x(self) -> float:
        return self.x + self.width / 2

    @property
    def center_y(self) -> float:
        return self.y + self.height / 2


@dataclass(frozen=True)
class CropWindow:
    x: int
    y: int
    width: int
    height: int


def detect_faces(
    frame: Any,
    model_path: str | Path,
    *,
    score_threshold: float = 0.8,
    nms_threshold: float = 0.3,
    top_k: int = 5000,
) -> list[DetectedFace]:
    """Detect faces in one BGR frame using a user-supplied YuNet ONNX model."""
    model = Path(model_path)
    if not model.is_file():
        raise FileNotFoundError(f"YuNet model not found: {model}")
    for name, value in (("score_threshold", score_threshold), ("nms_threshold", nms_threshold)):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 < value <= 1:
            raise ValueError(f"{name} must be a finite number in (0, 1].")
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
        raise ValueError("top_k must be a positive integer.")
    try:
        height, width = frame.shape[:2]
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError("frame must be an image array with height and width.") from exc
    if width < 1 or height < 1:
        raise ValueError("frame dimensions must be positive.")
    try:
        import cv2
    except ImportError as exc:
        raise FaceDetectionUnavailable(
            "Face detection is optional. Install it with: pip install -r requirements-face.txt"
        ) from exc
    factory = getattr(cv2, "FaceDetectorYN_create", None)
    if factory is None:
        factory = getattr(getattr(cv2, "FaceDetectorYN", None), "create", None)
    if factory is None:
        raise FaceDetectionUnavailable("Installed OpenCV does not expose FaceDetectorYN; install opencv-python-headless 4.10+.")
    detector = factory(str(model), "", (int(width), int(height)), float(score_threshold), float(nms_threshold), int(top_k))
    _, raw_faces = detector.detect(frame)
    if raw_faces is None:
        return []
    result: list[DetectedFace] = []
    for row in raw_faces:
        if len(row) < 15:
            continue
        x, y, face_width, face_height, score = float(row[0]), float(row[1]), float(row[2]), float(row[3]), float(row[14])
        if all(math.isfinite(v) for v in (x, y, face_width, face_height, score)) and face_width > 0 and face_height > 0:
            result.append(DetectedFace(x, y, face_width, face_height, score))
    return sorted(result, key=lambda face: face.score, reverse=True)


def plan_vertical_crop(
    frame_width: int,
    frame_height: int,
    faces: Iterable[DetectedFace],
    *,
    aspect_width: int = 9,
    aspect_height: int = 16,
) -> CropWindow:
    """Plan a 9:16 crop centered on the highest-confidence detected face."""
    if any(isinstance(v, bool) or not isinstance(v, int) or v < 1 for v in (frame_width, frame_height, aspect_width, aspect_height)):
        raise ValueError("Frame and aspect dimensions must be positive integers.")
    candidates = list(faces)
    if not candidates:
        raise ValueError("At least one detected face is required.")
    face = max(candidates, key=lambda item: item.score)
    if not all(math.isfinite(v) for v in (face.x, face.y, face.width, face.height, face.score)) or face.width <= 0 or face.height <= 0:
        raise ValueError("Face coordinates and dimensions must be finite and positive.")
    target_ratio = aspect_width / aspect_height
    frame_ratio = frame_width / frame_height
    if frame_ratio >= target_ratio:
        crop_height = frame_height
        crop_width = min(frame_width, max(1, round(frame_height * target_ratio)))
        center_x = face.center_x
        x = round(center_x - crop_width / 2)
        x = max(0, min(frame_width - crop_width, x))
        return CropWindow(x=x, y=0, width=crop_width, height=crop_height)
    crop_width = frame_width
    crop_height = min(frame_height, max(1, round(frame_width / target_ratio)))
    center_y = face.center_y
    y = round(center_y - crop_height / 2)
    y = max(0, min(frame_height - crop_height, y))
    return CropWindow(x=0, y=y, width=crop_width, height=crop_height)
