from __future__ import annotations

import json
import math
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any


def _ass_time(seconds: float) -> str:
    centiseconds = max(0, int(round(seconds * 100)))
    hours, remainder = divmod(centiseconds, 360000)
    minutes, remainder = divmod(remainder, 6000)
    whole_seconds, cs = divmod(remainder, 100)
    return f"{hours}:{minutes:02d}:{whole_seconds:02d}.{cs:02d}"


def _ass_text(value: str) -> str:
    # Keep user transcript text from injecting ASS override tags.
    return value.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\r", " ").replace("\n", " ")


def _split_caption_words(
    parsed: list[tuple[float, float, str]],
    *,
    max_words: int,
    max_duration: float,
    max_pause: float,
) -> list[list[tuple[float, float, str]]]:
    """Make short readable karaoke events while retaining original word timing."""
    groups: list[list[tuple[float, float, str]]] = []
    current: list[tuple[float, float, str]] = []
    for item in parsed:
        if current:
            elapsed = item[1] - current[0][0]
            pause = item[0] - current[-1][1]
            previous_text = current[-1][2]
            sentence_end = previous_text.endswith((".", "!", "?", "…"))
            if len(current) >= max_words or elapsed > max_duration or pause > max_pause or sentence_end:
                groups.append(current)
                current = []
        current.append(item)
    if current:
        groups.append(current)
    return groups


def word_segments_to_ass(
    segments: Iterable[Mapping[str, Any]],
    *,
    clip_start: float = 0.0,
    clip_end: float | None = None,
    width: int = 1080,
    height: int = 1920,
    font_name: str = "Arial",
    font_size: int = 72,
    max_words_per_line: int = 5,
    max_line_seconds: float = 2.6,
    max_pause_seconds: float = 0.65,
) -> str:
    """Create readable, word-synchronized ASS karaoke captions.

    Long transcript segments are split into short caption beats. Pauses and
    punctuation create natural boundaries; word timestamps remain source-accurate.
    """
    try:
        start_limit = float(clip_start)
        end_limit = float(clip_end) if clip_end is not None else math.inf
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Clip bounds must be numeric.") from exc
    if not math.isfinite(start_limit) or start_limit < 0 or (clip_end is not None and not math.isfinite(end_limit)) or end_limit <= start_limit:
        raise ValueError("Clip bounds must satisfy 0 <= clip_start < clip_end.")
    if any(isinstance(v, bool) or not isinstance(v, int) or v <= 0 for v in (width, height, font_size, max_words_per_line)):
        raise ValueError("ASS dimensions, font size and max_words_per_line must be positive integers.")
    if not math.isfinite(max_line_seconds) or max_line_seconds <= 0 or not math.isfinite(max_pause_seconds) or max_pause_seconds < 0:
        raise ValueError("Caption timing limits must be finite and non-negative.")
    if not isinstance(font_name, str) or not font_name.strip() or any(ch in font_name for ch in (",", "\r", "\n")):
        raise ValueError("Font name must be non-empty and cannot contain commas or newlines.")

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},&H00FFFFFF,&H0000D7FF,&H00101010,&H80000000,1,0,0,0,100,100,0,0,1,4,1,2,70,70,560,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: list[str] = []
    for segment in segments:
        raw_words = segment.get("words") if isinstance(segment, Mapping) else None
        if not isinstance(raw_words, list):
            continue
        parsed: list[tuple[float, float, str]] = []
        for word in raw_words:
            if not isinstance(word, Mapping):
                continue
            try:
                word_start, word_end = float(word["start"]), float(word["end"])
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
            word_text = str(word.get("text", "")).strip()
            if not word_text or not math.isfinite(word_start) or not math.isfinite(word_end) or word_end <= word_start:
                continue
            left, right = max(word_start, start_limit), min(word_end, end_limit)
            if right > left:
                parsed.append((left, right, word_text))
        if not parsed:
            continue
        parsed.sort(key=lambda item: (item[0], item[1]))
        previous_end = -math.inf
        for left, right, _ in parsed:
            if left < previous_end:
                raise ValueError("Word timestamps must not overlap within a subtitle event.")
            previous_end = right

        for group in _split_caption_words(
            parsed, max_words=max_words_per_line,
            max_duration=max_line_seconds, max_pause=max_pause_seconds,
        ):
            event_start = group[0][0] - start_limit
            event_end = group[-1][1] - start_limit
            karaoke: list[str] = []
            for left, right, word_text in group:
                word_offset_cs = max(0, int(round((left - group[0][0]) * 100)))
                duration_cs = max(1, int(round((right - left) * 100)))
                karaoke.append(f"{{\\kt{word_offset_cs}}}{{\\k{duration_cs}}}{_ass_text(word_text)}")
            events.append(f"Dialogue: 0,{_ass_time(event_start)},{_ass_time(event_end)},Default,,0,0,0,,{' '.join(karaoke)}")
    return header + "\n".join(events) + ("\n" if events else "")


def transcription_json_to_ass(
    json_path: str | Path,
    *,
    clip_start: float,
    clip_end: float,
    width: int = 1080,
    height: int = 1920,
) -> str:
    """Load Etap 1 transcription JSON and create clip-relative word karaoke ASS."""
    try:
        data = json.loads(Path(json_path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read transcription JSON: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("segments"), list):
        raise ValueError("Transcription JSON must contain a 'segments' list.")
    return word_segments_to_ass(
        data["segments"], clip_start=clip_start, clip_end=clip_end,
        width=width, height=height,
    )
