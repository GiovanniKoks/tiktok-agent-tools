from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Protocol

from ..transcribe.whisper import Segment
from .models import (
    AudioSignals,
    CandidateWindow,
    FinderSettings,
    ScoreContribution,
    ScoreResult,
    Utterance,
)

_WORD_RE = re.compile(r"[\w']+", re.UNICODE)
_SENTENCE_END_RE = re.compile(r"[.!?…]\s*$")
_LAUGHTER_RE = re.compile(
    r"\b(ha|haha|hehe|hihi|lol|lmao|laugh|laughs|laughter|smiech|śmiech)\b",
    re.IGNORECASE,
)

QUESTION_WORDS = {"how", "why", "what", "when", "who", "jak", "dlaczego", "co", "kto", "como", "por", "que", "warum", "wie"}
CONTRAST_WORDS = {"but", "however", "actually", "instead", "yet", "wait", "ale", "jednak", "właściwie", "czekaj", "pero", "sin", "embargo", "aber", "eigentlich"}
STORY_WORDS = {"then", "after", "when", "yesterday", "last", "first", "potem", "wczoraj", "najpierw", "później", "después", "ayer", "danach", "gestern"}
ABSOLUTE_WORDS = {"never", "always", "everyone", "nobody", "worst", "best", "wrong", "stop", "nigdy", "zawsze", "wszyscy", "nikt", "najgorszy", "najlepszy", "źle", "nunca", "siempre", "nie", "immer"}
EMOTION_WORDS = {"amazing", "incredible", "shocking", "love", "hate", "unbelievable", "niesamowite", "szokujące", "kocham", "nienawidzę", "increíble", "choquant"}
HUMOR_WORDS = {"funny", "joke", "hilarious", "śmieszne", "żart", "divertido", "lustig"}


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def words(text: str) -> list[str]:
    return [w.lower() for w in _WORD_RE.findall(text)]


def sentence_count(text: str) -> int:
    return len([part for part in re.split(r"[.!?]+", text) if part.strip()])


def _short_hook(text: str, limit: int = 180) -> str:
    clean = normalize_text(text)
    if len(clean) <= limit:
        return clean
    cut = clean[:limit].rsplit(" ", 1)[0]
    return cut + "..."


def _ends_sentence(text: str) -> bool:
    return bool(_SENTENCE_END_RE.search(text.strip()))


def build_utterances(segments: list[Segment], settings: FinderSettings) -> list[Utterance]:
    utterances: list[Utterance] = []
    current: Utterance | None = None

    for index, seg in enumerate(segments):
        text = normalize_text(seg.text)
        if not text:
            continue
        if current is None:
            current = Utterance(start=float(seg.start), end=float(seg.end), text=text, segment_indices=[index])
            continue

        gap = float(seg.start) - current.end
        complete = _ends_sentence(current.text) or len(words(current.text)) >= 18
        if gap > settings.max_gap_seconds or complete:
            utterances.append(current)
            current = Utterance(start=float(seg.start), end=float(seg.end), text=text, segment_indices=[index])
        else:
            current.end = float(seg.end)
            current.text = normalize_text(current.text + " " + text)
            current.segment_indices.append(index)
            current.sentence_count += sentence_count(text)

    if current is not None:
        utterances.append(current)
    return utterances


def build_windows(utterances: list[Utterance], settings: FinderSettings) -> list[CandidateWindow]:
    windows: list[CandidateWindow] = []
    seen: set[tuple[float, float]] = set()

    for i, first in enumerate(utterances):
        parts = [first]
        start = first.start
        end = first.end

        def add_window() -> None:
            duration = end - start
            if duration < settings.min_seconds or (start, end) in seen:
                return
            seen.add((start, end))
            text = normalize_text(" ".join(p.text for p in parts))
            windows.append(
                CandidateWindow(
                    start=start,
                    end=end,
                    text=text,
                    hook=_short_hook(parts[0].text),
                    utterances=list(parts),
                )
            )

        for following in utterances[i + 1:]:
            if following.start - end > settings.max_gap_seconds * 2:
                break
            if following.end - start > settings.max_seconds:
                break
            parts.append(following)
            end = following.end
            add_window()
        add_window()
    return windows


def text_similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, normalize_text(a).lower(), normalize_text(b).lower()).ratio()


def _overlap_ratio(a: ClipWindowLike, b: ClipWindowLike) -> float:
    inter = max(0.0, min(a.end, b.end) - max(a.start, b.start))
    return inter / max(min(a.duration, b.duration), 0.1)


ClipWindowLike = CandidateWindow  # alias for readability in type hints


def _clamped_level(value: float) -> float:
    if value > 1.0:
        return max(0.0, min(1.0, (value + 60.0) / 60.0))
    return max(0.0, min(1.0, value))


class ClipScorer(Protocol):
    def score(
        self,
        window: CandidateWindow,
        language: str,
        audio: AudioSignals,
        settings: FinderSettings,
    ) -> ScoreResult: ...


class HeuristicScorer:
    """Default CPU scorer.

    Uses transcript structure, punctuation, multilingual signal words and optional
    audio cues. It is deterministic and replaceable by a local AI model later.
    """

    def score(
        self,
        window: CandidateWindow,
        language: str,
        audio: AudioSignals,
        settings: FinderSettings,
    ) -> ScoreResult:
        del language
        contributions: list[ScoreContribution] = []

        def add(name: str, value: float, reason: str) -> None:
            if abs(value) > 1e-6:
                contributions.append(ScoreContribution(name=name, value=round(value, 4), reason=reason))

        text = window.text
        lower = text.lower()
        hook_lower = window.hook.lower()
        all_words = words(text)
        hook_words = words(window.hook)
        word_count = len(all_words)
        duration = max(window.duration, 0.1)
        density = word_count / duration

        add("full_sentences", 1.2, "pełne zdania na granicach klipu")
        if density >= 1.0:
            add("speech_density", min(1.2, density / 3.0), "większa gęstość wypowiedzi")

        question = "?" in hook_lower or any(w in QUESTION_WORDS for w in hook_words[:12])
        punctuation_energy = text.count("!") + text.count("?")
        if question:
            add("hook_question", 1.6, "pytanie na starcie")
        if punctuation_energy:
            add("punctuation_energy", min(1.0, punctuation_energy * 0.2), "wyraźna emocja w interpunkcji")

        contrast = sum(1 for w in all_words if w in CONTRAST_WORDS)
        story = sum(1 for w in all_words if w in STORY_WORDS)
        absolute = sum(1 for w in all_words if w in ABSOLUTE_WORDS)
        emotion = sum(1 for w in all_words if w in EMOTION_WORDS)
        humor = sum(1 for w in all_words if w in HUMOR_WORDS) + bool(_LAUGHTER_RE.search(text))
        sentence_num = sentence_count(text)

        hook_score = 1.6 if question else 0.0
        hook_score += 0.7 if len(hook_words) <= 14 else 0.0
        hook_score += 0.4 if window.utterances and window.utterances[0].duration <= settings.hook_seconds else 0.0

        humor_score = 1.8 if humor else 0.0
        humor_score += 0.8 if punctuation_energy >= 2 else 0.0
        humor_score += 0.5 if len(window.utterances) >= 2 and len(words(window.utterances[-1].text)) <= 12 else 0.0

        emotion_score = 1.4 if punctuation_energy else 0.0
        emotion_score += 0.9 if emotion else 0.0

        surprise_score = 1.5 if contrast else 0.0
        surprise_score += 0.8 if any(w in {"wait", "actually", "czekaj", "właściwie", "eigentlich"} for w in all_words) else 0.0
        surprise_score += 0.6 if question and contrast else 0.0

        story_score = 1.3 if story >= 2 and len(window.utterances) >= 3 else 0.0
        story_score += 0.7 if duration >= 30 else 0.0
        story_score += 0.5 if sentence_num >= 3 else 0.0

        controversy_score = 1.5 if absolute else 0.0
        controversy_score += 0.8 if contrast else 0.0
        controversy_score += 0.7 if question else 0.0

        categories = {
            "hook": hook_score,
            "humor": humor_score,
            "emotion": emotion_score,
            "surprise": surprise_score,
            "story": story_score,
            "controversy": controversy_score,
        }
        category = max(categories, key=categories.get)
        category_value = categories[category]
        if category_value <= 0:
            category = "story"
        add("category_" + category, category_value, "dominujący sygnał: " + category)

        silence_ratio = 0.0
        peak_count = 0
        dynamic = 0.0
        if audio.available:
            overlap = 0.0
            for silence in audio.silences:
                overlap += max(0.0, min(window.end, silence.end) - max(window.start, silence.start))
            silence_ratio = overlap / duration
            levels = [_clamped_level(p.level) for p in audio.volume if window.start <= p.time <= window.end]
            if levels:
                peak_count = sum(1 for level in levels if level >= 0.75)
                dynamic = max(levels) - min(levels)
            if peak_count:
                add("volume_peak", min(1.2, 0.4 * peak_count), "skok głośności")
            if dynamic >= 0.25:
                add("volume_dynamic", 0.6, "zmiana dynamiki dźwięku")
            if silence_ratio > 0.25:
                add("silence_penalty", -min(1.5, silence_ratio * 2.0), "długa cisza obniża ocenę")

        if word_count:
            repeats = word_count - len(set(all_words))
            if repeats / word_count > 0.25:
                add("repeat_penalty", -0.6, "powtórzenia w tekście")

        score = 2.0 + sum(c.value for c in contributions)
        score = max(0.0, min(10.0, score))
        reasons = [c.reason for c in sorted(contributions, key=lambda c: c.value, reverse=True) if c.value > 0]
        reason = "; ".join(reasons[:4]) if reasons else "spójny fragment bez wyraźnego hooka"
        return ScoreResult(score=score, category=category, reason=reason, reasons=reasons, contributions=contributions)
