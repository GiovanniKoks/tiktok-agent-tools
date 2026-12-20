from __future__ import annotations

from ..transcribe.whisper import Segment
from .models import AudioSignals, ClipCandidate, FinderSettings
from .scene_intelligence import SceneEvidence, fuse_scene_evidence
from .scoring import ClipScorer, HeuristicScorer, build_utterances, build_windows, text_similarity
from .metadata import build_clip_metadata


def _overlaps(a: ClipCandidate, b: ClipCandidate, ratio: float) -> bool:
    inter = max(0.0, min(a.end, b.end) - max(a.start, b.start))
    return inter / max(min(a.duration, b.duration), 0.1) > ratio


class ClipFinder:
    """Rank transcript and local-model scene observations in one candidate list.

    Vision/audio backends remain pluggable and local. The scene evidence input
    also allows visual-only clips when no speech was detected.
    """

    def __init__(self, settings: FinderSettings | None = None, scorer: ClipScorer | None = None) -> None:
        self.settings = settings or FinderSettings()
        self.scorer: ClipScorer = scorer or HeuristicScorer()

    def find(
        self,
        segments: list[Segment],
        language: str | None = "unknown",
        audio_signals: AudioSignals | None = None,
        scene_evidence: list[SceneEvidence] | None = None,
    ) -> list[ClipCandidate]:
        audio = audio_signals or AudioSignals()
        lang = (language or "unknown").strip() or "unknown"
        utterances = build_utterances(segments, self.settings)
        scored: list[ClipCandidate] = []

        for window in build_windows(utterances, self.settings):
            result = self.scorer.score(window, lang, audio, self.settings)
            title, summary, metadata_confidence = build_clip_metadata(window.text, lang)
            scored.append(ClipCandidate(
                start=window.start, end=window.end, duration=window.duration,
                score=result.score, category=result.category, hook=window.hook,
                reason=result.reason, transcript=window.text, language=lang,
                reasons=result.reasons, score_breakdown=result.breakdown(),
                audio_signals_used=audio.available,
                timestamps_approximate=any(u.timestamps_approximate for u in window.utterances),
                title=title, summary=summary, metadata_confidence=metadata_confidence,
            ))

        # A local vision/audio model can emit event observations independently
        # of speech. Do not require a transcript for gift reveals, gameplay,
        # physical comedy, reactions, or other visual moments.
        if scene_evidence:
            for scene in fuse_scene_evidence(
                scene_evidence,
                min_seconds=self.settings.min_seconds,
                max_seconds=self.settings.max_seconds,
                top_k=max(self.settings.top_k * 4, self.settings.top_k),
            ):
                evidence_text = "; ".join(scene.reasons[:3])
                scored.append(ClipCandidate(
                    start=scene.start, end=scene.end, duration=scene.duration,
                    score=scene.score, category=scene.category,
                    hook=evidence_text[:180] or "Wykryte wydarzenie",
                    reason="Wykryto wydarzenie przez lokalną analizę sceny.",
                    transcript="", language=lang,
                    reasons=scene.reasons,
                    score_breakdown={"scene_evidence": round(scene.score, 3)},
                    audio_signals_used=any(item.category == "audio" for item in scene.evidence),
                    timestamps_approximate=False,
                    title=scene.category.replace("_", " ").title(),
                    summary=evidence_text,
                    metadata_confidence="model_evidence",
                ))

        if not scored:
            return []

        scored.sort(key=lambda c: (-c.score, c.start))
        picked: list[ClipCandidate] = []
        for candidate in scored:
            too_similar = any(
                _overlaps(candidate, other, self.settings.overlap_ratio)
                or (
                    candidate.transcript and other.transcript
                    and text_similarity(candidate.transcript, other.transcript) >= self.settings.similarity_threshold
                )
                for other in picked
            )
            if too_similar:
                continue
            picked.append(candidate)
            if len(picked) >= self.settings.top_k:
                break

        return sorted(picked, key=lambda c: c.start)
