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
    """Create a bounded, piecewise-linear FFmpeg expression for crop x/y."""
    if not times or len(times) != len(values):
        raise ValueError("At least one matching timestamp/value pair is required.")
    if any(not math.isfinite(value) for value in (*times, *values)):
        raise ValueError("Crop timestamps and coordinates must be finite.")
    if any(times[index] >= times[index + 1] for index in range(len(times) - 1)):
        raise ValueError("Crop timestamps must be strictly increasing.")
    if len(times) == 1:
        return f"{values[0]:.3f}"
    expression = f"{values[-1]:.3f}"
    for index in range(len(times) - 2, -1, -1):
        t0, t1 = times[index], times[index + 1]
        v0, v1 = values[index], values[index + 1]
        interpolation = f"({v0:.3f}+({v1-v0:.3f})*(t-{t0:.3f})/{t1-t0:.3f})"
        expression = f"if(lt(t,{t1:.3f}),{interpolation},{expression})"
    # Do not extrapolate the first motion segment backwards before its sample.
    return f"if(lt(t,{times[0]:.3f}),{values[0]:.3f},{expression})"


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
    """Build a smoothly panning, fixed-size FFmpeg crop from face observations.

    FFmpeg evaluates crop width/height at initialization and x/y per frame.
    Therefore zoom is held at max_zoom for this crop while the crop position
    follows the smoothed face trajectory. This avoids unsupported dynamic
    width/height expressions and keeps the filter compatible with FFmpeg 7.
    """
    if not (math.isfinite(clip_start) and math.isfinite(clip_end) and 0 <= clip_start < clip_end):
        raise ValueError("Clip range must satisfy finite 0 <= start < end.")
    if output_width < 2 or output_height < 2 or output_width % 2 or output_height % 2:
        raise ValueError("Output dimensions must be positive even numbers.")
    if not math.isfinite(max_zoom) or not 1 <= max_zoom <= 3:
        raise ValueError("max_zoom must be finite and between 1 and 3.")
    if not math.isfinite(smoothing) or not 0 < smoothing <= 1:
        raise ValueError("smoothing must be finite and in (0, 1].")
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
    target_ratio = output_width / output_height
    if source_width / source_height >= target_ratio:
        base_width = round(source_height * target_ratio)
        base_height = source_height
    else:
        base_width = source_width
        base_height = round(source_width / target_ratio)
    crop_width = max(2, min(source_width, round(base_width / max_zoom)))
    crop_height = max(2, min(source_height, round(crop_width / target_ratio)))
    if crop_height > base_height / max_zoom + 1:
        crop_height = max(2, round(base_height / max_zoom))
        crop_width = max(2, min(source_width, round(crop_height * target_ratio)))
    times = [frame.timestamp for frame in frames]
    x_values, y_values = [], []
    for frame in frames:
        center_x = frame.x + frame.width / 2
        center_y = frame.y + frame.height / 2
        x_values.append(float(max(0, min(source_width - crop_width, round(center_x - crop_width / 2)))))
        y_values.append(float(max(0, min(source_height - crop_height, round(center_y - crop_height / 2)))))
    return (
        f"crop=w={crop_width}:h={crop_height}:"
        f"x='{_piecewise_expression(times, x_values)}':"
        f"y='{_piecewise_expression(times, y_values)}'"
    )
