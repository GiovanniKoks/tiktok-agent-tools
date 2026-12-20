from __future__ import annotations

from pathlib import Path
from typing import Any

from .faces import FaceDetectionUnavailable, detect_faces
from .zoom import FocusObservation


def _cv2_module() -> Any:
    try:
        import cv2
    except ImportError as exc:
        raise FaceDetectionUnavailable(
            "Video face tracking is optional. Install it with: pip install -r requirements-face.txt"
        ) from exc
    required = ("VideoCapture", "goodFeaturesToTrack", "calcOpticalFlowPyrLK")
    if any(not hasattr(cv2, name) for name in required):
        raise FaceDetectionUnavailable("The installed OpenCV build does not support optical-flow tracking.")
    return cv2


def track_faces_in_video(
    video_path: str | Path,
    model_path: str | Path,
    *,
    sample_interval: float = 0.25,
    detect_every: int = 4,
    max_samples: int = 2000,
    min_points: int = 4,
) -> list[FocusObservation]:
    """Detect and track a face through a local video using CPU optical flow.

    YuNet re-detects faces periodically. Between detections, Lucas-Kanade
    optical flow follows features inside the selected face region. The returned
    observations can be passed directly to plan_smart_zoom. This does not
    identify a person or determine who is speaking.
    """
    import math

    if not math.isfinite(sample_interval) or sample_interval <= 0:
        raise ValueError("sample_interval must be a finite positive number.")
    if isinstance(detect_every, bool) or not isinstance(detect_every, int) or detect_every < 1:
        raise ValueError("detect_every must be a positive integer.")
    if isinstance(max_samples, bool) or not isinstance(max_samples, int) or max_samples < 1:
        raise ValueError("max_samples must be a positive integer.")
    if isinstance(min_points, bool) or not isinstance(min_points, int) or min_points < 1:
        raise ValueError("min_points must be a positive integer.")

    cv2 = _cv2_module()
    import numpy as np

    source = Path(video_path)
    if not source.is_file():
        raise FileNotFoundError(f"Input video not found: {source}")
    if not Path(model_path).is_file():
        raise FileNotFoundError(f"YuNet model not found: {model_path}")
    capture = cv2.VideoCapture(str(source))
    if not capture.isOpened():
        capture.release()
        raise ValueError(f"Could not open video: {source}")

    observations: list[FocusObservation] = []
    previous_gray = None
    points = None
    previous_center = None
    previous_box = None
    frame_index = 0
    sample_index = 0
    next_sample_time = 0.0
    fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0)
    if not math.isfinite(fps) or fps <= 0:
        capture.release()
        raise ValueError("Video does not report a valid frame rate.")

    try:
        while sample_index < max_samples:
            ok, frame = capture.read()
            if not ok:
                break
            timestamp = frame_index / fps
            frame_index += 1
            if timestamp + 1e-9 < next_sample_time:
                continue
            next_sample_time += sample_interval
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            height, width = gray.shape[:2]
            if height < 2 or width < 2:
                continue

            should_detect = sample_index % detect_every == 0 or points is None or len(points) < min_points
            face = None
            if should_detect:
                detected = detect_faces(frame, model_path)
                if detected:
                    if previous_center is None:
                        face = max(detected, key=lambda item: item.score)
                    else:
                        face = min(
                            detected,
                            key=lambda item: (item.center_x - previous_center[0]) ** 2
                            + (item.center_y - previous_center[1]) ** 2,
                        )
                    x1 = max(0, int(face.x))
                    y1 = max(0, int(face.y))
                    x2 = min(width, int(face.x + face.width))
                    y2 = min(height, int(face.y + face.height))
                    mask = np.zeros(gray.shape, dtype="uint8")
                    mask[y1:y2, x1:x2] = 255
                    points = cv2.goodFeaturesToTrack(
                        gray, mask=mask, maxCorners=40, qualityLevel=0.01,
                        minDistance=4, blockSize=7,
                    )
                    previous_box = (x1, y1, x2, y2)
                    previous_center = (face.center_x, face.center_y)
                    confidence = face.score
                else:
                    # Reset the identity anchor after a missed detection so a
                    # later scene cannot inherit a stale target from before a cut.
                    points = None
                    previous_box = None
                    previous_center = None
                    confidence = 0.0
            elif previous_gray is not None and points is not None:
                next_points, status, _ = cv2.calcOpticalFlowPyrLK(
                    previous_gray, gray, points, None,
                    winSize=(21, 21), maxLevel=3,
                    criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 20, 0.03),
                )
                good_mask = status.reshape(-1) == 1 if next_points is not None and status is not None else None
                good = next_points[good_mask] if good_mask is not None else np.empty((0, 1, 2), dtype="float32")
                if len(good) >= min_points and previous_box is not None:
                    old_center = previous_center
                    old_mean = points.reshape(-1, 2).mean(axis=0)
                    new_mean = good.reshape(-1, 2).mean(axis=0)
                    dx = float(new_mean[0] - old_mean[0])
                    dy = float(new_mean[1] - old_mean[1])
                    moved_box = (
                        max(0, min(width, round(previous_box[0] + dx))),
                        max(0, min(height, round(previous_box[1] + dy))),
                        max(0, min(width, round(previous_box[2] + dx))),
                        max(0, min(height, round(previous_box[3] + dy))),
                    )
                    # Discard points that drift outside the tracked face box.
                    xy = good.reshape(-1, 2)
                    inside = (
                        (xy[:, 0] >= moved_box[0]) & (xy[:, 0] < moved_box[2])
                        & (xy[:, 1] >= moved_box[1]) & (xy[:, 1] < moved_box[3])
                    )
                    good = good[inside]
                    if len(good) >= min_points:
                        previous_center = (
                            min(width, max(0.0, old_center[0] + dx)),
                            min(height, max(0.0, old_center[1] + dy)),
                        )
                        points = good.reshape(-1, 1, 2).astype("float32")
                        previous_box = moved_box
                        confidence = max(0.0, 0.85 * (len(good) / max(1, len(status))))
                    else:
                        points = None
                        previous_box = None
                        previous_center = None
                        confidence = 0.0
                else:
                    points = None
                    previous_box = None
                    previous_center = None
                    confidence = 0.0
            else:
                confidence = 0.0

            if previous_center is not None and confidence > 0:
                area_ratio = 0.0
                if previous_box is not None:
                    x1, y1, x2, y2 = previous_box
                    area_ratio = max(0, x2 - x1) * max(0, y2 - y1) / float(width * height)
                importance = min(1.0, max(0.25, math.sqrt(area_ratio) * 3.0))
                observations.append(FocusObservation(
                    timestamp=timestamp, x=previous_center[0], y=previous_center[1],
                    confidence=min(1.0, max(0.0, confidence)), importance=importance,
                ))
            previous_gray = gray
            sample_index += 1
    finally:
        capture.release()
    return observations
