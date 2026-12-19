from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import math


class SceneDetectionUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class SceneBoundary:
    start: float
    end: float

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)

    def to_dict(self) -> dict[str, float]:
        return {"start": round(self.start, 3), "end": round(self.end, 3), "duration": round(self.duration, 3)}


def detect_scenes(video_path: str | Path, threshold: float = 27.0, min_scene_len: int = 15) -> list[SceneBoundary]:
    """Detect local visual shot boundaries; this does not score clip quality."""
    source = Path(video_path)
    if not source.is_file():
        raise FileNotFoundError(f"Video not found: {source}")
    try:
        threshold_value = float(threshold)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("threshold must be a finite positive number.") from exc
    if not math.isfinite(threshold_value) or threshold_value <= 0:
        raise ValueError("threshold must be a finite positive number.")
    if isinstance(min_scene_len, bool) or not isinstance(min_scene_len, int) or min_scene_len < 1:
        raise ValueError("min_scene_len must be a positive integer number of frames.")
    try:
        from scenedetect import ContentDetector, detect
    except ImportError as exc:
        raise SceneDetectionUnavailable("PySceneDetect is optional. Install it with: pip install scenedetect-headless") from exc
    raw_scenes = detect(str(source), ContentDetector(threshold=threshold_value, min_scene_len=min_scene_len))
    boundaries: list[SceneBoundary] = []
    for start_time, end_time in raw_scenes:
        start = float(start_time.get_seconds())
        end = float(end_time.get_seconds())
        if end > start:
            boundaries.append(SceneBoundary(start=start, end=end))
    return boundaries
