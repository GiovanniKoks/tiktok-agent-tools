from __future__ import annotations

import json
import math
from dataclasses import asdict
from pathlib import Path
from typing import Any

from ..transcribe.whisper import Segment
from .models import AudioSignals, ClipCandidate, FinderSettings, Silence, VolumePoint
from .scene_intelligence import SceneEvidence


class ClipFinderInputError(ValueError):
    pass


def _number(value: Any, name: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as e:
        raise ClipFinderInputError(f"{name} must be a finite number, got: {value!r}") from e
    if not math.isfinite(number):
        raise ClipFinderInputError(f"{name} must be a finite number, got: {value!r}")
    return number


def load_transcript(path: str | Path) -> tuple[list[Segment], str, str]:
    p = Path(path)
    if not p.exists():
        raise ClipFinderInputError(f"Transcript not found: {p}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ClipFinderInputError(f"Invalid transcript JSON: {p}: {e}") from e

    if isinstance(data, list):
        data = {"segments": data, "language": "unknown", "source_file": ""}
    if not isinstance(data, dict):
        raise ClipFinderInputError("Transcript JSON must be an object with a 'segments' list.")

    raw_segments = data.get("segments") or []
    if not isinstance(raw_segments, list):
        raise ClipFinderInputError("Transcript 'segments' must be a list.")

    segments: list[Segment] = []
    for index, raw in enumerate(raw_segments):
        if not isinstance(raw, dict):
            raise ClipFinderInputError(f"Segment {index} must be an object.")
        start = _number(raw.get("start", 0.0), f"segment {index} start")
        end = _number(raw.get("end", 0.0), f"segment {index} end")
        text = str(raw.get("text", "") or "").strip()
        if start < 0 or end < 0:
            raise ClipFinderInputError(f"Segment {index} timestamps must be non-negative.")
        if end < start:
            raise ClipFinderInputError(f"Segment {index} end is earlier than start.")
        raw_words = raw.get("words")
        parsed_words = None
        if raw_words is not None:
            if not isinstance(raw_words, list):
                raise ClipFinderInputError(f"Segment {index} words must be a list when provided.")
            parsed_words = []
            previous_word_end = start
            for word_index, word in enumerate(raw_words):
                if not isinstance(word, dict):
                    raise ClipFinderInputError(f"Segment {index} word {word_index} must be an object.")
                word_start = _number(word.get("start"), f"segment {index} word {word_index} start")
                word_end = _number(word.get("end"), f"segment {index} word {word_index} end")
                word_text = str(word.get("text", "") or "").strip()
                if not word_text:
                    raise ClipFinderInputError(f"Segment {index} word {word_index} text must not be empty.")
                if word_start < 0 or word_end < word_start:
                    raise ClipFinderInputError(f"Segment {index} word {word_index} has invalid timestamps.")
                if word_start < previous_word_end - 0.05:
                    raise ClipFinderInputError(f"Segment {index} word timestamps must be ordered and non-overlapping.")
                if word_start < start - 0.05 or word_end > end + 0.05:
                    raise ClipFinderInputError(f"Segment {index} word timestamps must stay within the segment.")
                item = {"start": word_start, "end": word_end, "text": word_text}
                if "probability" in word:
                    item["probability"] = _number(word["probability"], f"segment {index} word {word_index} probability")
                parsed_words.append(item)
                previous_word_end = word_end
        if text:
            segments.append(Segment(start=start, end=end, text=text, words=parsed_words))

    segments.sort(key=lambda s: s.start)
    language = str(data.get("language") or "unknown").strip() or "unknown"
    source_file = str(data.get("source_file") or "")
    return segments, language, source_file


def _pair(raw: Any, first: str, second: str, label: str) -> tuple[float, float]:
    if isinstance(raw, dict):
        missing = [key for key in (first, second) if key not in raw]
        if missing:
            raise ClipFinderInputError(f"{label} is missing required field(s): {', '.join(missing)}")
        return _number(raw[first], f"{label} {first}"), _number(raw[second], f"{label} {second}")
    if isinstance(raw, (list, tuple)) and len(raw) >= 2:
        return _number(raw[0], f"{label} first"), _number(raw[1], f"{label} second")
    raise ClipFinderInputError(f"{label} must contain {first} and {second} values.")


def load_audio_signals(path: str | Path | None) -> AudioSignals:
    if not path:
        return AudioSignals()
    p = Path(path)
    if not p.exists():
        raise ClipFinderInputError(f"Audio signals file not found: {p}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ClipFinderInputError(f"Invalid audio signals JSON: {p}: {e}") from e
    if not isinstance(data, dict):
        raise ClipFinderInputError("Audio signals JSON must be an object.")

    silences_raw = data.get("silences", [])
    volume_raw = data.get("volume", [])
    if silences_raw is None:
        silences_raw = []
    if volume_raw is None:
        volume_raw = []
    if not isinstance(silences_raw, list):
        raise ClipFinderInputError("Audio signals 'silences' must be a list.")
    if not isinstance(volume_raw, list):
        raise ClipFinderInputError("Audio signals 'volume' must be a list.")

    silences: list[Silence] = []
    for index, raw in enumerate(silences_raw):
        start, end = _pair(raw, "start", "end", f"silence {index}")
        if start < 0 or end < 0:
            raise ClipFinderInputError(f"Silence {index} timestamps must be non-negative.")
        if end < start:
            raise ClipFinderInputError(f"Silence {index} end is earlier than start.")
        silences.append(Silence(start=start, end=end))

    volume: list[VolumePoint] = []
    for index, raw in enumerate(volume_raw):
        timestamp, level = _pair(raw, "time", "level", f"volume {index}")
        if timestamp < 0:
            raise ClipFinderInputError(f"Volume point {index} time must be non-negative.")
        if level > 1.0:
            level = max(0.0, min(1.0, (level + 60.0) / 60.0))
        volume.append(VolumePoint(time=timestamp, level=max(0.0, min(1.0, level))))

    return AudioSignals(silences=silences, volume=volume)


def candidates_to_json(
    candidates: list[ClipCandidate],
    language: str,
    settings: FinderSettings,
    source_file: str = "",
    audio_signals_used: bool = False,
) -> dict[str, Any]:
    return {
        "source_file": source_file,
        "language": language or "unknown",
        "count": len(candidates),
        "settings": asdict(settings),
        "audio_signals_used": bool(audio_signals_used),
        "candidates": [c.to_dict() for c in candidates],
    }


def write_json(path: str | Path, payload: dict[str, Any]) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def load_scene_evidence(path: str | Path | None) -> list[SceneEvidence]:
    """Load timestamped observations produced by a local vision/audio model.

    Accepted JSON shape: {"evidence": [{"start": 1, "end": 4,
    "kind": "gift_opening", "confidence": 0.9, "source": "local_vision",
    "category": "visual", "explanation": "...", "region": [x,y,w,h]}]}.
    """
    if not path:
        return []
    p = Path(path)
    if not p.exists():
        raise ClipFinderInputError(f"Scene evidence file not found: {p}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ClipFinderInputError(f"Invalid scene evidence JSON: {p}: {exc}") from exc
    raw_items = data.get("evidence") if isinstance(data, dict) else data
    if not isinstance(raw_items, list):
        raise ClipFinderInputError("Scene evidence JSON must be a list or an object with an 'evidence' list.")
    parsed: list[SceneEvidence] = []
    for index, raw in enumerate(raw_items):
        if not isinstance(raw, dict):
            raise ClipFinderInputError(f"Scene evidence item {index} must be an object.")
        try:
            region = raw.get("region")
            parsed.append(SceneEvidence(
                start=_number(raw.get("start"), f"scene evidence {index} start"),
                end=_number(raw.get("end"), f"scene evidence {index} end"),
                kind=str(raw.get("kind") or ""),
                confidence=_number(raw.get("confidence"), f"scene evidence {index} confidence"),
                source=str(raw.get("source") or ""),
                explanation=str(raw.get("explanation") or ""),
                category=str(raw.get("category") or "visual"),
                region=tuple(_number(v, f"scene evidence {index} region") for v in region) if region is not None else None,
            ))
        except (TypeError, ValueError) as exc:
            raise ClipFinderInputError(f"Invalid scene evidence item {index}: {exc}") from exc
    return parsed
