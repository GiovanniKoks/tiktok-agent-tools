from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
import shutil
import subprocess
from typing import Any


class QAUnavailable(RuntimeError):
    """Raised when ffprobe is missing or returns unreadable metadata."""


@dataclass(frozen=True)
class QAIssue:
    code: str
    message: str


@dataclass(frozen=True)
class ClipQAReport:
    path: Path
    passed: bool
    width: int | None
    height: int | None
    duration: float | None
    video_codec: str | None
    audio_codec: str | None
    issues: tuple[QAIssue, ...]


def _positive_int(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive integer.")
    return value


def inspect_clip(
    path: str | Path,
    *,
    ffprobe: str = "ffprobe",
    expected_width: int = 1080,
    expected_height: int = 1920,
    expected_duration: float | None = None,
    duration_tolerance: float = 0.75,
    require_audio: bool = False,
) -> ClipQAReport:
    """Check rendered video metadata; this does not assess visual or legal quality."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"Video not found: {source}")
    if not isinstance(ffprobe, str) or not ffprobe.strip():
        raise ValueError("ffprobe must be a non-empty executable name or path.")
    if not isinstance(require_audio, bool):
        raise ValueError("require_audio must be a boolean.")
    expected_width = _positive_int(expected_width, "expected_width")
    expected_height = _positive_int(expected_height, "expected_height")
    if expected_duration is not None and (isinstance(expected_duration, bool) or not isinstance(expected_duration, (int, float)) or not math.isfinite(expected_duration) or expected_duration <= 0):
        raise ValueError("expected_duration must be a finite positive number or None.")
    if isinstance(duration_tolerance, bool) or not isinstance(duration_tolerance, (int, float)) or not math.isfinite(duration_tolerance) or duration_tolerance < 0:
        raise ValueError("duration_tolerance must be a finite non-negative number.")
    executable = shutil.which(ffprobe)
    if not executable:
        raise QAUnavailable(f"ffprobe executable not found: {ffprobe}. Install FFmpeg and add it to PATH.")
    command = [executable, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(source)]
    try:
        completed = subprocess.run(command, check=True, capture_output=True, text=True)
        payload = json.loads(completed.stdout)
    except (OSError, subprocess.CalledProcessError, json.JSONDecodeError, TypeError) as exc:
        detail = getattr(exc, "stderr", None) or str(exc)
        raise QAUnavailable(f"Could not inspect video with ffprobe: {detail}") from exc
    if not isinstance(payload, dict):
        raise QAUnavailable("ffprobe returned invalid JSON: expected an object.")
    streams = payload.get("streams", [])
    if not isinstance(streams, list):
        raise QAUnavailable("ffprobe returned an invalid streams field.")
    if any(not isinstance(stream, dict) for stream in streams):
        raise QAUnavailable("ffprobe returned an invalid stream entry.")
    format_data = payload.get("format") or {}
    if not isinstance(format_data, dict):
        raise QAUnavailable("ffprobe returned an invalid format field.")
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    issues: list[QAIssue] = []
    width = video.get("width") if video else None
    height = video.get("height") if video else None
    video_codec = video.get("codec_name") if video else None
    audio_codec = audio.get("codec_name") if audio else None
    try:
        duration = float(format_data.get("duration"))
        if not math.isfinite(duration) or duration <= 0:
            duration = None
    except (TypeError, ValueError):
        duration = None
    if video is None:
        issues.append(QAIssue("missing_video", "No video stream was found."))
    else:
        if width != expected_width or height != expected_height:
            issues.append(QAIssue("wrong_dimensions", f"Expected {expected_width}x{expected_height}, got {width}x{height}."))
        if video_codec != "h264":
            issues.append(QAIssue("unexpected_video_codec", f"Expected H.264 video, got {video_codec or 'unknown'}."))
    if duration is None:
        issues.append(QAIssue("invalid_duration", "Video duration is missing or invalid."))
    elif expected_duration is not None and abs(duration - float(expected_duration)) > duration_tolerance:
        issues.append(QAIssue("duration_mismatch", f"Expected about {expected_duration:.2f}s (tolerance {duration_tolerance:.2f}s), got {duration:.2f}s."))
    if require_audio and audio is None:
        issues.append(QAIssue("missing_audio", "An audio stream is required but was not found."))
    if audio is not None and audio_codec != "aac":
        issues.append(QAIssue("unexpected_audio_codec", f"Expected AAC audio, got {audio_codec or 'unknown'}."))
    return ClipQAReport(source, not issues, width, height, duration, video_codec, audio_codec, tuple(issues))
