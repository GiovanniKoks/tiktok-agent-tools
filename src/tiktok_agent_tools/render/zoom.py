from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable


@dataclass(frozen=True)
class FocusObservation:
    """A detected point of interest in source-frame coordinates."""
    timestamp: float
    x: float
    y: float
    confidence: float = 1.0
    importance: float = 1.0


@dataclass(frozen=True)
class ZoomFrame:
    """Smoothed crop window for one sampled timestamp."""
    timestamp: float
    x: float
    y: float
    width: int
    height: int
    zoom: float


def plan_smart_zoom(
    frame_width: int,
    frame_height: int,
    observations: Iterable[FocusObservation],
    *,
    aspect_width: int = 9,
    aspect_height: int = 16,
    max_zoom: float = 1.6,
    smoothing: float = 0.35,
    min_confidence: float = 0.35,
) -> list[ZoomFrame]:
    """Plan stable 9:16 zoom windows around timestamped points of interest.

    This is a deterministic crop planner, not an object detector. Supply
    observations from a detector/tracker (gameplay target, face, cursor, etc.).
    Missing/low-confidence observations hold the previous framing. Coordinates
    are in the original source frame and timestamps must be strictly increasing.
    """
    dimensions = (frame_width, frame_height, aspect_width, aspect_height)
    if any(isinstance(v, bool) or not isinstance(v, int) or v < 1 for v in dimensions):
        raise ValueError("Frame and aspect dimensions must be positive integers.")
    if isinstance(max_zoom, bool) or not isinstance(max_zoom, (int, float)) or not math.isfinite(max_zoom) or max_zoom < 1 or max_zoom > 3:
        raise ValueError("max_zoom must be finite and between 1 and 3.")
    if isinstance(smoothing, bool) or not isinstance(smoothing, (int, float)) or not math.isfinite(smoothing) or not 0 < smoothing <= 1:
        raise ValueError("smoothing must be in (0, 1].")
    if isinstance(min_confidence, bool) or not isinstance(min_confidence, (int, float)) or not math.isfinite(min_confidence) or not 0 <= min_confidence <= 1:
        raise ValueError("min_confidence must be in [0, 1].")

    base_ratio = aspect_width / aspect_height
    if frame_width / frame_height >= base_ratio:
        base_height = frame_height
        base_width = min(frame_width, max(1, round(frame_height * base_ratio)))
    else:
        base_width = frame_width
        base_height = min(frame_height, max(1, round(frame_width / base_ratio)))

    samples = list(observations)
    previous_time = -math.inf
    center_x, center_y = frame_width / 2, frame_height / 2
    current_zoom = 1.0
    result: list[ZoomFrame] = []
    for sample in samples:
        values = (sample.timestamp, sample.x, sample.y, sample.confidence, sample.importance)
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values):
            raise ValueError("Observation values must be finite numbers.")
        if sample.timestamp <= previous_time:
            raise ValueError("Observation timestamps must be strictly increasing.")
        if not 0 <= sample.confidence <= 1 or not 0 <= sample.importance <= 1:
            raise ValueError("Observation confidence and importance must be in [0, 1].")
        previous_time = sample.timestamp

        if sample.confidence >= min_confidence:
            target_x = min(frame_width, max(0.0, sample.x))
            target_y = min(frame_height, max(0.0, sample.y))
            target_zoom = 1.0 + (max_zoom - 1.0) * sample.confidence * sample.importance
            center_x += (target_x - center_x) * smoothing
            center_y += (target_y - center_y) * smoothing
            current_zoom += (target_zoom - current_zoom) * smoothing

        crop_width = max(2, min(frame_width, round(base_width / current_zoom)))
        crop_height = max(2, min(frame_height, round(base_height / current_zoom)))
        # Keep the requested aspect ratio after integer rounding.
        crop_width = min(frame_width, max(2, round(crop_height * base_ratio)))
        crop_height = min(frame_height, max(2, round(crop_width / base_ratio)))
        left = round(center_x - crop_width / 2)
        top = round(center_y - crop_height / 2)
        left = max(0, min(frame_width - crop_width, left))
        top = max(0, min(frame_height - crop_height, top))
        result.append(ZoomFrame(sample.timestamp, left, top, crop_width, crop_height, current_zoom))
    return result
