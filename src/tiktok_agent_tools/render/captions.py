from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from typing import Any


def _ass_time(seconds: float) -> str:
    centiseconds = max(0, int(round(seconds * 100)))
    hours, remainder = divmod(centiseconds, 360000)
    minutes, remainder = divmod(remainder, 6000)
    whole_seconds, cs = divmod(remainder, 100)
    return f"{hours}:{minutes:02d}:{whole_seconds:02d}.{cs:02d}"


def _ass_text(value: str) -> str:
    # ASS override blocks use braces; backslashes can start override tags.
    return value.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}").replace("\\n", " ")


def word_segments_to_ass(
    segments: Iterable[Mapping[str, Any]],
    *,
    clip_start: float = 0.0,
    clip_end: float | None = None,
    width: int = 1080,
    height: int = 1920,
    font_name: str = "Arial",
    font_size: int = 62,
) -> str:
    """Create an ASS subtitle file with per-word karaoke highlighting.

    Word timestamps are absolute source-media seconds. Events are clipped and
    shifted to the rendered clip's timeline. Segments without word timestamps
    are skipped rather than inventing word timings.
    """
    try:
        start_limit = float(clip_start)
        end_limit = float(clip_end) if clip_end is not None else math.inf
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Clip bounds must be finite numbers.") from exc
    if not math.isfinite(start_limit) or start_limit < 0 or end_limit <= start_limit:
        raise ValueError("Clip bounds must satisfy 0 <= clip_start < clip_end.")
    if isinstance(width, bool) or isinstance(height, bool) or not isinstance(width, int) or not isinstance(height, int) or width <= 0 or height <= 0:
        raise ValueError("ASS resolution must use positive integer dimensions.")
    if isinstance(font_size, bool) or not isinstance(font_size, int) or font_size <= 0:
        raise ValueError("Font size must be a positive integer.")
    if not font_name or any(ch in font_name for ch in ",\\r\\n"):
        raise ValueError("Font name must be non-empty and cannot contain commas or newlines.")

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},{font_size},&H00FFFFFF,&H0000D7FF,&H00101010,&H80000000,1,0,0,0,100,100,0,0,1,4,1,2,70,70,180,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events: list[str] = []
    for segment in segments:
        raw_words = segment.get("words") if isinstance(segment, Mapping) else None
        if not isinstance(raw_words, list) or not raw_words:
            continue
        parsed: list[tuple[float, float, str]] = []
        for word in raw_words:
            if not isinstance(word, Mapping):
                continue
            try:
                word_start = float(word["start"])
                word_end = float(word["end"])
            except (KeyError, TypeError, ValueError, OverflowError):
                continue
            text = str(word.get("text", "")).strip()
            if not text or not math.isfinite(word_start) or not math.isfinite(word_end) or word_end <= word_start:
                continue
            left, right = max(word_start, start_limit), min(word_end, end_limit)
            if right > left:
                parsed.append((left, right, text))
        if not parsed:
            continue
        parsed.sort(key=lambda item: (item[0], item[1]))
        karaoke: list[str] = []
        previous_end = -math.inf
        for left, right, text in parsed:
            if left < previous_end:
                raise ValueError("Word timestamps must not overlap within a subtitle event.")
            duration_cs = max(1, int(round((right - left) * 100)))
            karaoke.append(f"{{\\\\k{duration_cs}}}{_ass_text(text)}")
            previous_end = right
        event_start = parsed[0][0] - start_limit
        event_end = parsed[-1][1] - start_limit
        events.append(f"Dialogue: 0,{_ass_time(event_start)},{_ass_time(event_end)},Default,,0,0,0,,{' '.join(karaoke)}")
    return header + "\\n".join(events) + ("\\n" if events else "")
