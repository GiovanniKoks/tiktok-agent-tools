from __future__ import annotations

from ..transcribe.whisper import Segment
from .models import AudioSignals, ClipCandidate, FinderSettings
from .scoring import ClipScorer, HeuristicScorer, build_utterances, build_windows, text_similarity\nfrom .metadata import build_clip_metadata


def _overlaps(a: ClipCandidate, b: ClipCandidate, ratio: float) -> bool:
    inter = max(0.0, min(a.end, b.end) - max(a.start, b.start))
    return inter / max(min(a.duration, b.duration), 0.1) > ratio


class ClipFinder:
    """Find short clip candidates from a timestamped transcript.

    The scorer is replaceable. A future local AI model can implement the
    ``ClipScorer.score`` contract used here instead of ``HeuristicScorer``.
    """

    def __init__(self, settings: FinderSettings | None = None, scorer: ClipScorer | None = None) -> None:
        self.settings = settings or FinderSettings()
        self.scorer: ClipScorer = scorer or HeuristicScorer()

    def find(
        self,
        segments: list[Segment],
        language: str | None = "unknown",
        audio_signals: AudioSignals | None = None,
    ) -> list[ClipCandidate]:
        audio = audio_signals or AudioSignals()
        lang = (language or "unknown").strip() or "unknown"
        utterances = build_utterances(segments, self.settings)
        if not utterances:
            return []

        scored: list[ClipCandidate] = []
        for window in build_windows(utterances, self.settings):
            result = self.scorer.score(window, lang, audio, self.settings)
            title, summary, metadata_confidence = build_clip_metadata(window.text, lang)
            scored.append(
                ClipCandidate(
                    start=window.start,
                    end=window.end,
                    duration=window.duration,
                    score=result.score,
                    category=result.category,
                    hook=window.hook,
                    reason=result.reason,
                    transcript=window.text,
                    language=lang,
                    reasons=result.reasons,
                    score_breakdown=result.breakdown(),
                    audio_signals_used=audio.available,
                    timestamps_approximate=any(u.timestamps_approximate for u in window.utterances),\n                    title=title,\n                    summary=summary,\n                    metadata_confidence=metadata_confidence,
                )
            )

        if not scored:
            return []

        scored.sort(key=lambda c: (-c.score, c.start))
        picked: list[ClipCandidate] = []
        for candidate in scored:
            too_similar = any(
                _overlaps(candidate, other, self.settings.overlap_ratio)
                or text_similarity(candidate.transcript, other.transcript) >= self.settings.similarity_threshold
                for other in picked
            )
            if too_similar:
                continue
            picked.append(candidate)
            if len(picked) >= self.settings.top_k:
                break

        return sorted(picked, key=lambda c: c.start)
