from __future__ import annotations

"""Local, model-agnostic scene evidence fusion for universal video highlights.

Vision/audio backends run on the user's machine and emit timestamped evidence.
This module deliberately does not call a cloud API or assume speech is present.
"""

from dataclasses import asdict, dataclass, field
import math
from typing import Any, Iterable


@dataclass(frozen=True)
class SceneEvidence:
    start: float
    end: float
    kind: str
    confidence: float
    source: str
    explanation: str = ""
    category: str = "visual"
    region: tuple[float, float, float, float] | None = None

    def __post_init__(self) -> None:
        if not math.isfinite(self.start) or not math.isfinite(self.end):
            raise ValueError("Evidence timestamps must be finite.")
        if self.start < 0 or self.end <= self.start:
            raise ValueError("Evidence must satisfy 0 <= start < end.")
        if not self.kind.strip() or not self.source.strip():
            raise ValueError("Evidence kind and source must be non-empty.")
        if not math.isfinite(self.confidence) or not 0.0 <= self.confidence <= 1.0:
            raise ValueError("Evidence confidence must be between 0 and 1.")
        if self.region is not None:
            if len(self.region) != 4 or any(not math.isfinite(v) for v in self.region):
                raise ValueError("Evidence region must contain four finite values.")
            x, y, width, height = self.region
            if x < 0 or y < 0 or width <= 0 or height <= 0 or x + width > 1 or y + height > 1:
                raise ValueError("Evidence region must be normalized inside the frame.")


@dataclass
class SceneCandidate:
    start: float
    end: float
    score: float
    category: str
    evidence: list[SceneEvidence] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)

    @property
    def duration(self) -> float:
        return self.end - self.start

    def to_dict(self) -> dict[str, Any]:
        return {
            "start": round(self.start, 3),
            "end": round(self.end, 3),
            "duration": round(self.duration, 3),
            "score": round(self.score, 3),
            "category": self.category,
            "reasons": list(self.reasons),
            "evidence": [asdict(item) for item in self.evidence],
        }


# Weights are normalized over evidence groups actually present in a candidate.
# Missing transcript must not suppress a visual-only gift reveal or gameplay event.
_GROUP_WEIGHTS = {
    "transcript": 0.30,
    "visual": 0.35,
    "audio": 0.20,
    "context": 0.10,
    "technical": 0.05,
}
_CATEGORY_PRIORITY = {
    "reaction": "emotion",
    "laughter": "humor",
    "gift_opening": "surprise",
    "object_reveal": "surprise",
    "gameplay_clutch": "surprise",
    "gameplay_fail": "humor",
    "unexpected_event": "surprise",
    "demonstration": "story",
    "scene_change": "story",
}


def _overlap_ratio(a: SceneEvidence, b: SceneEvidence) -> float:
    intersection = max(0.0, min(a.end, b.end) - max(a.start, b.start))
    return intersection / max(min(a.end - a.start, b.end - b.start), 1e-9)


def _merge_evidence(items: Iterable[SceneEvidence], merge_gap: float) -> list[list[SceneEvidence]]:
    ordered = sorted(items, key=lambda item: (item.start, item.end))
    clusters: list[list[SceneEvidence]] = []
    for item in ordered:
        if not clusters or item.start > max(e.end for e in clusters[-1]) + merge_gap:
            clusters.append([item])
        else:
            clusters[-1].append(item)
    return clusters


def fuse_scene_evidence(
    evidence: Iterable[SceneEvidence],
    *,
    min_seconds: float = 3.0,
    max_seconds: float = 60.0,
    merge_gap: float = 2.5,
    top_k: int = 8,
    duplicate_overlap: float = 0.55,
) -> list[SceneCandidate]:
    """Fuse local transcript/audio/vision observations into ranked moments.

    Each evidence item is a timestamped observation, not a clip by itself.
    Overlapping observations become one candidate. Visual-only and audio-only
    candidates remain eligible; absent modalities are not treated as negatives.
    """
    values = list(evidence)
    for name, value in (("min_seconds", min_seconds), ("max_seconds", max_seconds),
                        ("merge_gap", merge_gap), ("duplicate_overlap", duplicate_overlap)):
        if not math.isfinite(value):
            raise ValueError(f"{name} must be finite.")
    if min_seconds <= 0 or max_seconds < min_seconds or merge_gap < 0:
        raise ValueError("Invalid candidate duration or merge gap.")
    if not 0 <= duplicate_overlap <= 1 or top_k < 1:
        raise ValueError("duplicate_overlap must be 0..1 and top_k must be positive.")
    candidates: list[SceneCandidate] = []

    for cluster in _merge_evidence(values, merge_gap):
        start = min(item.start for item in cluster)
        end = max(item.end for item in cluster)
        if end - start < min_seconds:
            # Keep short detections when their surrounding context can form a
            # usable clip; pad symmetrically without crossing time zero.
            midpoint = (start + end) / 2
            start = max(0.0, midpoint - min_seconds / 2)
            end = start + min_seconds
        if end - start > max_seconds:
            end = start + max_seconds
        grouped: dict[str, list[float]] = {}
        for item in cluster:
            group = item.category if item.category in _GROUP_WEIGHTS else "visual"
            grouped.setdefault(group, []).append(item.confidence)
        active_weight = sum(_GROUP_WEIGHTS[group] for group in grouped)
        score = sum(
            _GROUP_WEIGHTS[group] * (sum(confidences) / len(confidences))
            for group, confidences in grouped.items()
        ) / max(active_weight, 1e-9)
        strongest = max(cluster, key=lambda item: item.confidence)
        category = _CATEGORY_PRIORITY.get(strongest.kind, strongest.kind)
        reasons = [
            f"{item.kind}: {item.explanation or item.source} (pewność {item.confidence:.2f})"
            for item in sorted(cluster, key=lambda item: item.confidence, reverse=True)
        ]
        candidates.append(SceneCandidate(start, end, score * 10.0, category, cluster, reasons))

    candidates.sort(key=lambda item: (item.score, item.duration), reverse=True)
    selected: list[SceneCandidate] = []
    for candidate in candidates:
        duplicate = any(
            max(0.0, min(candidate.end, chosen.end) - max(candidate.start, chosen.start))
            / max(min(candidate.duration, chosen.duration), 1e-9) >= duplicate_overlap
            for chosen in selected
        )
        if not duplicate:
            selected.append(candidate)
        if len(selected) >= top_k:
            break
    return sorted(selected, key=lambda item: item.start)
