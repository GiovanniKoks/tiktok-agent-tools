from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Any


@dataclass
class Silence:
    start: float
    end: float

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


@dataclass
class VolumePoint:
    time: float
    level: float


@dataclass
class AudioSignals:
    silences: list[Silence] = field(default_factory=list)
    volume: list[VolumePoint] = field(default_factory=list)

    @property
    def available(self) -> bool:
        return bool(self.silences or self.volume)


@dataclass
class Utterance:
    start: float
    end: float
    text: str
    segment_indices: list[int] = field(default_factory=list)
    sentence_count: int = 1
    timestamps_approximate: bool = False

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


@dataclass
class CandidateWindow:
    start: float
    end: float
    text: str
    hook: str
    utterances: list[Utterance]
    prev_text: str | None = None
    next_text: str | None = None

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


@dataclass
class ScoreContribution:
    name: str
    value: float
    reason: str


@dataclass
class ScoreResult:
    score: float
    category: str
    reason: str
    reasons: list[str]
    contributions: list[ScoreContribution]

    def breakdown(self) -> dict[str, float]:
        return {c.name: round(c.value, 3) for c in self.contributions}


@dataclass
class ClipCandidate:
    start: float
    end: float
    duration: float
    score: float
    category: str
    hook: str
    reason: str
    transcript: str
    language: str
    reasons: list[str] = field(default_factory=list)
    score_breakdown: dict[str, float] = field(default_factory=dict)
    audio_signals_used: bool = False
    timestamps_approximate: bool = False
    title: str = "Clip highlight"
    summary: str = ""
    metadata_confidence: str = "low"

    def to_dict(self) -> dict[str, Any]:
        return {
            "start": round(float(self.start), 3),
            "end": round(float(self.end), 3),
            "duration": round(float(self.duration), 3),
            "score": round(float(self.score), 3),
            "category": self.category,
            "hook": self.hook,
            "reason": self.reason,
            "transcript": self.transcript,
            "language": self.language,
            "reasons": list(self.reasons),
            "score_breakdown": dict(self.score_breakdown),
            "audio_signals_used": bool(self.audio_signals_used),
            "timestamps_approximate": bool(self.timestamps_approximate),\n            "title": self.title,\n            "summary": self.summary,\n            "metadata_confidence": self.metadata_confidence,
        }


@dataclass
class FinderSettings:
    min_seconds: float = 15.0
    max_seconds: float = 60.0
    top_k: int = 3
    hook_seconds: float = 3.0
    max_gap_seconds: float = 0.9
    overlap_ratio: float = 0.35
    similarity_threshold: float = 0.78

    def __post_init__(self) -> None:
        numeric = {
            "min_seconds": self.min_seconds,
            "max_seconds": self.max_seconds,
            "hook_seconds": self.hook_seconds,
            "max_gap_seconds": self.max_gap_seconds,
            "overlap_ratio": self.overlap_ratio,
            "similarity_threshold": self.similarity_threshold,
        }
        for name, value in numeric.items():
            try:
                finite = math.isfinite(float(value))
            except (TypeError, ValueError, OverflowError):
                finite = False
            if not finite:
                raise ValueError(f"{name} must be a finite number.")
        try:
            top_k_number = float(self.top_k)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("top_k must be a finite integer.") from exc
        if not math.isfinite(top_k_number) or not top_k_number.is_integer():
            raise ValueError("top_k must be a finite integer.")
        top_k = int(top_k_number)
        self.min_seconds = max(1.0, float(self.min_seconds))
        self.max_seconds = max(self.min_seconds, float(self.max_seconds))
        self.top_k = max(1, top_k)
        self.hook_seconds = max(0.5, float(self.hook_seconds))
        self.max_gap_seconds = max(0.0, float(self.max_gap_seconds))
        self.overlap_ratio = min(1.0, max(0.0, float(self.overlap_ratio)))
        self.similarity_threshold = min(1.0, max(0.0, float(self.similarity_threshold)))
