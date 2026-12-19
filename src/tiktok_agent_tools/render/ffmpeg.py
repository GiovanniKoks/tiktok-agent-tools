from __future__ import annotations

import math
import shutil
import subprocess
from pathlib import Path


class RenderError(RuntimeError):
    pass


def _filter_path(path: Path) -> str:
    # FFmpeg filter syntax needs forward slashes and an escaped drive colon on Windows.
    value = str(path.resolve()).replace("\\", "/")
    value = value.replace(":", r"\:").replace("'", r"\'")
    return value


def build_video_filter(width: int = 1080, height: int = 1920, subtitles: Path | None = None, crop_filter: str | None = None) -> str:
    if width <= 0 or height <= 0 or width % 2 or height % 2:
        raise ValueError("Output dimensions must be positive even numbers.")
    if crop_filter is not None:
        if not crop_filter.startswith("crop="):
            raise ValueError("crop_filter must be a complete FFmpeg crop filter.")
        filters = [crop_filter, f"scale={width}:{height}:flags=lanczos", "setsar=1"]
    else:
        filters = [f"scale={width}:{height}:flags=lanczos:force_original_aspect_ratio=increase", f"crop={width}:{height}", "setsar=1"]
    if subtitles is not None:
        if not subtitles.is_file():
            raise FileNotFoundError(f"Subtitle file not found: {subtitles}")
        filters.append(
            "subtitles='" + _filter_path(subtitles) + "':force_style='FontName=Arial,FontSize=18,Outline=2,Shadow=1,Alignment=2,MarginV=120'"
        )
    return ",".join(filters)


def render_clip(
    input_path: str | Path,
    output_path: str | Path,
    start: float,
    end: float,
    subtitles: str | Path | None = None,
    width: int = 1080,
    height: int = 1920,
    preset: str = "medium",
    crf: int = 18,
    overwrite: bool = False,
    ffmpeg: str = "ffmpeg",
    crop_filter: str | None = None,
) -> Path:
    source = Path(input_path)
    target = Path(output_path)
    if not source.is_file():
        raise FileNotFoundError(f"Input video not found: {source}")
    try:
        start_value, end_value = float(start), float(end)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Clip range must use finite numbers.") from exc
    if not math.isfinite(start_value) or not math.isfinite(end_value) or start_value < 0 or end_value <= start_value:
        raise ValueError("Clip range must satisfy finite 0 <= start < end.")
    if isinstance(crf, bool) or not isinstance(crf, int) or not 0 <= crf <= 51:
        raise ValueError("CRF must be an integer between 0 and 51.")
    if preset not in {"ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow"}:
        raise ValueError("Unsupported x264 preset.")
    if not shutil.which(ffmpeg):
        raise RenderError(f"FFmpeg executable not found: {ffmpeg}. Install FFmpeg and add it to PATH.")
    if target.exists() and not overwrite:
        raise FileExistsError(f"Output already exists: {target}. Set overwrite=True to replace it.")
    target.parent.mkdir(parents=True, exist_ok=True)
    subtitle_path = Path(subtitles) if subtitles is not None else None
    video_filter = build_video_filter(width, height, subtitle_path, crop_filter=crop_filter)
    command = [
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y" if overwrite else "-n",
        "-ss", f"{start_value:.3f}", "-i", str(source), "-t", f"{end_value - start_value:.3f}",
        "-vf", video_filter, "-map", "0:v:0", "-map", "0:a?",
        "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart", str(target),
    ]
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or str(exc)).strip()
        raise RenderError(f"FFmpeg render failed: {detail}") from exc
    if not target.is_file() or target.stat().st_size == 0:
        raise RenderError("FFmpeg completed without producing a non-empty output file.")
    return target
