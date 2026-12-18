from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass
class Segment:
    start: float
    end: float
    text: str

    def to_dict(self) -> dict:
        return {"start": round(self.start, 3), "end": round(self.end, 3), "text": self.text.strip()}


@dataclass
class TranscriptionResult:
    source_file: str
    language: str
    language_probability: float
    duration: float
    segments: list[Segment]
    text: str

    def to_dict(self) -> dict:
        return {
            "source_file": self.source_file,
            "language": self.language,
            "language_probability": round(self.language_probability, 4),
            "duration": round(self.duration, 3),
            "text": self.text.strip(),
            "segments": [s.to_dict() for s in self.segments],
        }


def _format_srt_time(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    ms = int(round(seconds * 1000))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, milli = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{milli:03d}"


def segments_to_srt(segments: Iterable[Segment]) -> str:
    lines: list[str] = []
    for i, seg in enumerate(segments, start=1):
        text = " ".join(seg.text.strip().split())
        if not text:
            continue
        lines.append(str(i))
        lines.append(f"{_format_srt_time(seg.start)} --> {_format_srt_time(seg.end)}")
        lines.append(text)
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def transcribe_file(
    input_path: str | Path,
    model_name: str = "small",
    device: str = "cpu",
    compute_type: str = "int8",
    language: str | None = None,
    beam_size: int = 5,
    vad_filter: bool = True,
) -> TranscriptionResult:
    """Transcribe media with faster-whisper (local, CPU-friendly)."""
    from faster_whisper import WhisperModel  # imported lazily for easier testing

    src = Path(input_path)
    if not src.exists():
        raise FileNotFoundError(f"Media file not found: {src}")

    model = WhisperModel(model_name, device=device, compute_type=compute_type)
    segments_iter, info = model.transcribe(
        str(src),
        language=language,  # None => auto-detect
        beam_size=beam_size,
        vad_filter=vad_filter,
    )

    segs: list[Segment] = []
    parts: list[str] = []
    for s in segments_iter:
        text = (s.text or "").strip()
        if not text:
            continue
        segs.append(Segment(start=float(s.start), end=float(s.end), text=text))
        parts.append(text)

    return TranscriptionResult(
        source_file=str(src.resolve()),
        language=getattr(info, "language", language or "unknown") or "unknown",
        language_probability=float(getattr(info, "language_probability", 0.0) or 0.0),
        duration=float(getattr(info, "duration", 0.0) or 0.0),
        segments=segs,
        text=" ".join(parts).strip(),
    )


def save_transcription(result: TranscriptionResult, output_dir: str | Path, basename: str | None = None) -> dict[str, str]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    base = basename or Path(result.source_file).stem
    json_path = out / f"{base}.json"
    srt_path = out / f"{base}.srt"
    json_path.write_text(json.dumps(result.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    srt_path.write_text(segments_to_srt(result.segments), encoding="utf-8")
    return {"json": str(json_path.resolve()), "srt": str(srt_path.resolve())}
