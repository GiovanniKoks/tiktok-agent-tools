from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path
from typing import Iterable

from .zoom import FocusObservation, plan_smart_zoom


def probe_video_size(path: str | Path, ffprobe: str = "ffprobe") -> tuple[int, int]:
    if not shutil.which(ffprobe):
        raise RuntimeError("ffprobe not found; install FFmpeg and add it to PATH.")
    result = subprocess.run(
        [ffprobe, "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height", "-of", "json", str(path)],
        check=True, capture_output=True, text=True,
    )
    streams = json.loads(result.stdout).get("streams", [])
    if not streams:
        raise ValueError(f"No video stream found in {path}")
    width, height = int(streams[0]["width"]), int(streams[0]["height"])
    if width < 2 or height < 2:
        raise ValueError("Video dimensions must be at least 2x2.")
    return width, height


def _piecewise_expression(times: list[float], values: list[float]) -> str:
    if not times or len(times) != len(values):
        raise ValueError("At least one matching timestamp/value pair is required.")
    if len(times) == 1:
        return f"{values[0]:.3f}"
    expression = f"{values[-1]:.3f}"
    for index in range(len(times) - 2, -1, -1):
        t0, t1 = times[index], times[index + 1]
        v0, v1 = values[index], values[index + 1]
        if t1 <= t0:
            continue
        interpolation = f"({v0:.3f}+({v1-v0:.3f})*(t-{t0:.3f})/{t1-t0:.3f})"
        expression = f"if(lt(t\,{t1:.3f})\,{interpolation}\,{expression})"
    return expression


def build_tracked_crop_filter(
    video_path: str | Path,
    observations: Iterable[FocusObservation],
    *,
    clip_start: float,
    clip_end: float,
    output_width: int = 1080,
    output_height: int = 1920,
    max_zoom: float = 1.35,
    smoothing: float = 0.3,
) -> str:
    """Build a time-varying FFmpeg crop filter from face-tracking observations."""
    if not (math.isfinite(clip_start) and math.isfinite(clip_end) and 0 <= clip_start < clip_end):
        raise ValueError("Clip range must satisfy finite 0 <= start < end.")
    if output_width < 2 or output_height < 2 or output_width % 2 or output_height % 2:
        raise ValueError("Output dimensions must be positive even numbers.")
    source_width, source_height = probe_video_size(video_path)
    selected = [
        FocusObservation(
            timestamp=max(0.0, item.timestamp - clip_start),
            x=item.x, y=item.y, confidence=item.confidence, importance=item.importance,
        )
        for item in observations
        if clip_start <= item.timestamp <= clip_end
    ]
    if not selected:
        raise ValueError("No face-tracking observations overlap this clip.")
    selected.sort(key=lambda item: item.timestamp)
    # Keep timestamps strictly increasing if a source reports duplicate frame times.
    deduped: list[FocusObservation] = []
    for item in selected:
        if deduped and item.timestamp <= deduped[-1].timestamp:
            continue
        deduped.append(item)
    frames = plan_smart_zoom(
        source_width, source_height, deduped,
        aspect_width=output_width, aspect_height=output_height,
        max_zoom=max_zoom, smoothing=smoothing,
    )
    times = [frame.timestamp for frame in frames]
    values = {
        "w": [float(frame.width) for frame in frames],
        "h": [float(frame.height) for frame in frames],
        "x": [float(frame.x) for frame in frames],
        "y": [float(frame.y) for frame in frames],
    }
    # Crop coordinates/dimensions are interpolated per output frame. FFmpeg
    # evaluates these expressions at frame rate, producing smooth camera motion.
    return "crop=" + ":".join(
        f"{key}='{_piecewise_expression(times, series)}'"
        for key, series in values.items()
    ) + ":eval=frame"
