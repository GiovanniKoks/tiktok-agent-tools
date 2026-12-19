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
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?…])\s+")
_NUMBER_RE = re.compile(
    r"\d|zero|one|two|three|four|five|ten|first|second|third|percent|procent|"
    r"seconds?|minutes?|sekund|rounds?|rundy|kills?|zabójstw|level|poziom",
    re.IGNORECASE,
)
_LAUGHTER_RE = re.compile(
    r"\b((?:ha)+|hehe|hihi|lol|lmao|xd|śmiech|smiech|laughter?)\b",
    re.IGNORECASE,
)
_PROPER_NAME_RE = re.compile(r"\b[A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]{2,}\b")

QUESTION_WORDS = {
    "how", "why", "what", "when", "who", "where",
    "jak", "dlaczego", "co", "kto", "gdzie",
    "como", "por", "que", "warum", "wie",
}
CONTRAST_WORDS = {
    "but", "however", "actually", "instead", "yet", "though", "although",
    "ale", "jednak", "właściwie", "pero", "sin", "embargo", "aber", "eigentlich",
}
STORY_WORDS = {
    "then", "after", "when", "yesterday", "last", "first", "next", "finally",
    "afterwards", "potem", "wczoraj", "najpierw", "później",
    "después", "ayer", "danach", "gestern",
}
STORY_PHRASES = {"w końcu", "in the end"}
ABSOLUTE_WORDS = {
    "never", "always", "everyone", "nobody", "worst", "best", "wrong", "stop",
    "nigdy", "zawsze", "wszyscy", "nikt", "najgorszy", "najlepszy", "źle",
    "nunca", "siempre", "immer",
}
PERSONAL_WORDS = {
    "love", "hate", "afraid", "scared", "proud", "angry", "hurt", "nervous",
    "kocham", "nienawidzę", "boję", "przeraża", "dumny", "zły", "przerażony",
}
HYPE_WORDS = {
    "amazing", "incredible", "shocking", "unbelievable",
    "niesamowite", "szokujące", "increíble", "choquant",
}
HUMOR_WORDS = {
    "funny", "joke", "hilarious", "lol", "lmao", "xd",
    "śmieszne", "żart", "divertido", "lustig",
}
RESOLUTION_WORDS = {
    "therefore", "finally", "turns out", "in the end", "result", "worked",
    "won", "lost", "failed", "fixed", "więc", "okazało się", "okazało",
    "w końcu", "wynik", "zadziałało", "wygrał", "wygrała", "przegrał",
    "przegrała", "nie wyszło", "naprawione",
}
CONFLICT_WORDS = {
    "wrong", "cheat", "cheated", "cheating", "rigged", "broken", "impossible",
    "ridiculous", "unfair", "argument", "disagree", "hacked", "scam",
    "źle", "oszukiwał", "oszukiwanie", "niesprawiedliwe", "kłótnia",
    "nie zgadzam", "oszustwo",
}
CONTEXT_START_WORDS = {
    "he", "she", "they", "it", "this", "that", "these", "those", "there",
    "him", "her", "them", "on", "ona", "oni", "to", "ten", "ta", "tam",
    "więc", "ale", "i", "oraz", "który", "która", "które",
}
DIRECT_ADDRESS_WORDS = {
    "you", "guys", "chat", "stream", "widzowie", "czat", "everyone",
    "everybody", "team", "players",
}
SURPRISE_PHRASES = {
    "no way", "did not expect", "didn't expect", "never thought",
    "i can't believe", "i cannot believe", "impossible",
    "nie spodziewałem", "nie spodziewałam", "nie wierzę", "niemożliwe",
}
CONFLICT_PHRASES = {
    "you are wrong", "that is wrong", "i disagree", "we disagree",
    "you cheated", "that is cheating", "it is rigged", "that is unfair",
    "nie zgadzam się", "to oszustwo", "niesprawiedliwe",
}
STAKE_PHRASES = {
    "i quit", "i tried", "i thought", "i can't", "i cannot", "i love",
    "i hate", "i failed", "i won", "i lost", "rzuciłem", "próbowałem",
    "myślałem", "nie dam rady", "kocham", "nienawidzę",
}
THOUGHT_STARTERS = {
    "so", "and", "but", "well", "okay", "ok", "yes", "no", "wait", "then",
    "więc", "ale", "no", "tak", "nie", "czekaj", "wtedy", "później",
}
CONTINUATION_WORDS = {"and", "but", "so", "because", "then", "więc", "ale", "i", "bo", "wtedy"}
UNRESOLVED_REFERENCES = {"it", "this", "that", "he", "she", "they", "to", "ten", "ta"}


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def words(text: str) -> list[str]:
    return [w.lower() for w in _WORD_RE.findall(text)]


def sentence_count(text: str) -> int:
    return len([part for part in re.split(r"[.!?…]+", text) if part.strip()])


def _short_hook(text: str, limit: int = 180) -> str:
    clean = normalize_text(text)
    if len(clean) <= limit:
        return clean
    cut = clean[:limit].rsplit(" ", 1)[0]
    return cut + "..."


def _ends_sentence(text: str) -> bool:
    return bool(_SENTENCE_END_RE.search(text.strip()))


def _starts_new_thought(text: str) -> bool:
    clean = normalize_text(text)
    if not clean:
        return False
    first_words = words(clean)
    if not first_words:
        return False
    if clean[0].isupper() or clean[0].isdigit() or clean[0] in "\"'“":
        return True
    return first_words[0] in QUESTION_WORDS or first_words[0] in THOUGHT_STARTERS


def _phrase_present(text: str, phrases: set[str]) -> bool:
    lower = normalize_text(text).lower()
    for phrase in phrases:
        if " " in phrase:
            if phrase in lower:
                return True
        elif re.search(rf"\b{re.escape(phrase)}\b", lower):
            return True
    return False


def _has_evidence(text: str) -> bool:
    return bool(_NUMBER_RE.search(text))


def _count_words(tokens: list[str], vocabulary: set[str]) -> int:
    return sum(1 for token in tokens if token in vocabulary)


def _is_question(text: str) -> bool:
    clean = normalize_text(text)
    if not clean:
        return False
    if "?" in clean:
        return True
    leading = words(clean)[:8]
    return bool(leading and leading[0] in QUESTION_WORDS)


def _question_in_window(window: CandidateWindow) -> bool:
    if _is_question(window.hook):
        return True
    return any(_is_question(utterance.text) for utterance in window.utterances[:2])


def _resolution_in_window(window: CandidateWindow) -> bool:
    if not window.utterances:
        return False
    last_text = window.utterances[-1].text
    if _phrase_present(last_text, RESOLUTION_WORDS):
        return True
    return _has_evidence(last_text) and len(words(last_text)) <= 14


def _has_named_topic(window: CandidateWindow) -> bool:
    sample = " ".join(utterance.text for utterance in window.utterances[:2])
    return bool(_PROPER_NAME_RE.search(sample))


def _context_dependent(window: CandidateWindow) -> bool:
    if not window.utterances:
        return False
    first = window.utterances[0]
    first_words = words(first.text)[:8]
    if not first_words:
        return False
    prev_text = normalize_text(window.prev_text or "")
    previous_open = bool(prev_text) and not _ends_sentence(prev_text)
    lower_start = first.text[:1].islower()
    continues = previous_open and (lower_start or first_words[0] in CONTINUATION_WORDS)
    unresolved = any(word in UNRESOLVED_REFERENCES for word in first_words) and not _has_named_topic(window)
    return first_words[0] in CONTEXT_START_WORDS or continues or unresolved


def _starts_clean(window: CandidateWindow) -> bool:
    if not window.utterances:
        return False
    first = window.utterances[0]
    if _context_dependent(window):
        return False
    return _starts_new_thought(first.text) or len(words(first.text)) >= 8


def _ends_clean(window: CandidateWindow) -> bool:
    if not window.utterances:
        return False
    last = window.utterances[-1]
    if _ends_sentence(last.text):
        return True
    if _resolution_in_window(window) and len(words(last.text)) <= 14:
        return True
    next_text = normalize_text(window.next_text or "")
    return bool(next_text) and _starts_new_thought(next_text)


def _setup_word_count(window: CandidateWindow) -> int:
    return sum(len(words(utterance.text)) for utterance in window.utterances[:-1])


def _punchline(window: CandidateWindow, punctuation_energy: int, audio_reaction: bool) -> bool:
    if not window.utterances:
        return False
    last_text = window.utterances[-1].text
    short = len(words(last_text)) <= 12
    last_has_humor = bool(_LAUGHTER_RE.search(last_text) or _count_words(words(last_text), HUMOR_WORDS))
    return (
        short
        and _setup_word_count(window) >= 8
        and (_resolution_in_window(window) or last_has_humor or punctuation_energy >= 2 or audio_reaction)
    )


def _split_segment_text(text: str, start: float, end: float) -> list[tuple[float, float, str]]:
    parts = [part.strip() for part in _SENTENCE_SPLIT_RE.split(text) if part.strip()]
    if len(parts) <= 1:
        return [(start, end, text)]

    counts = [max(1, len(words(part))) for part in parts]
    total = sum(counts)
    span = max(0.0, end - start)
    cursor = start
    result: list[tuple[float, float, str]] = []
    for index, (part, count) in enumerate(zip(parts, counts)):
        part_end = end if index == len(parts) - 1 else cursor + span * count / total
        result.append((cursor, part_end, part))
        cursor = part_end
    return result


def build_utterances(segments: list[Segment], settings: FinderSettings) -> list[Utterance]:
    utterances: list[Utterance] = []
    current: Utterance | None = None

    for index, seg in enumerate(segments):
        text = normalize_text(seg.text)
        if not text:
            continue
        for part_start, part_end, part_text in _split_segment_text(text, float(seg.start), float(seg.end)):
            if current is None:
                current = Utterance(
                    start=part_start,
                    end=part_end,
                    text=part_text,
                    segment_indices=[index],
                    sentence_count=1,
                )
                continue

            gap = part_start - current.end
            current_words = len(words(current.text))
            next_starts_new = _starts_new_thought(part_text)
            complete = _ends_sentence(current.text) or current_words >= 24
            if gap > settings.max_gap_seconds or complete or (current_words >= 14 and next_starts_new):
                utterances.append(current)
                current = Utterance(
                    start=part_start,
                    end=part_end,
                    text=part_text,
                    segment_indices=[index],
                    sentence_count=1,
                )
            else:
                current.end = part_end
                current.text = normalize_text(current.text + " " + part_text)
                current.segment_indices.append(index)
                current.sentence_count += max(1, sentence_count(part_text))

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

        def emit() -> None:
            duration = end - start
            if duration < settings.min_seconds or duration > settings.max_seconds:
                return
            if (start, end) in seen:
                return
            seen.add((start, end))
            text = normalize_text(" ".join(part.text for part in parts))
            next_index = i + len(parts)
            windows.append(
                CandidateWindow(
                    start=start,
                    end=end,
                    text=text,
                    hook=_short_hook(parts[0].text),
                    utterances=list(parts),
                    prev_text=utterances[i - 1].text if i > 0 else None,
                    next_text=utterances[next_index].text if next_index < len(utterances) else None,
                )
            )

        for following in utterances[i + 1:]:
            if following.start - end > settings.max_gap_seconds * 2:
                break
            if following.end - start > settings.max_seconds:
                break
            parts.append(following)
            end = following.end
            emit()
        emit()
    return windows


def text_similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, normalize_text(a).lower(), normalize_text(b).lower()).ratio()


def _clamped_level(value: float) -> float:
    if value > 1.0:
        return max(0.0, min(1.0, (value + 60.0) / 60.0))
    return max(0.0, min(1.0, value))


def _audio_cues(window: CandidateWindow, audio: AudioSignals) -> tuple[list[tuple[str, float, str]], bool]:
    cues: list[tuple[str, float, str]] = []
    if not audio.available:
        return cues, False

    duration = max(window.duration, 0.1)
    overlap = 0.0
    for silence in audio.silences:
        overlap += max(0.0, min(window.end, silence.end) - max(window.start, silence.start))
    silence_ratio = overlap / duration

    levels = [
        (point.time, _clamped_level(point.level))
        for point in audio.volume
        if window.start <= point.time <= window.end + 1.5
    ]
    tail_start = window.start + 0.75 * duration
    peak_count = sum(1 for _, level in levels if level >= 0.75)
    reaction = any(time >= tail_start and level >= 0.75 for time, level in levels)

    if peak_count:
        cues.append(("volume_peak", min(1.2, 0.4 * peak_count), "skok głośności w klipie"))
    if levels:
        dynamic = max(level for _, level in levels) - min(level for _, level in levels)
        if dynamic >= 0.25:
            cues.append(("volume_dynamic", 0.6, "zmiana dynamiki dźwięku"))
    if reaction:
        cues.append(("audio_reaction", 0.6, "głośność rośnie przy końcu, możliwa reakcja; heurystyka dźwiękowa"))
    if silence_ratio > 0.25:
        cues.append(("silence_penalty", -min(1.5, silence_ratio * 2.0), "długa cisza obniża ocenę"))
    return cues, reaction


class ClipScorer(Protocol):
    """Contract for the current heuristic and a future local AI model."""

    def score(
        self,
        window: CandidateWindow,
        language: str,
        audio: AudioSignals,
        settings: FinderSettings,
    ) -> ScoreResult: ...


class HeuristicScorer:
    """Default CPU scorer.

    Uses transcript structure, punctuation, multilingual signal words and
    optional audio cues. Everything here is a heuristic: the scorer does not
    inspect images, faces or mimic and does not claim real emotion recognition.
    Audio reactions are only loudness changes supplied in a JSON file.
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
        hook_text = window.hook or (window.utterances[0].text if window.utterances else "")
        all_words = words(text)
        hook_words = words(hook_text)
        word_count = len(all_words)
        duration = max(window.duration, 0.1)
        density = word_count / duration
        first = window.utterances[0] if window.utterances else None
        last = window.utterances[-1] if window.utterances else None

        audio_cues, audio_reaction = _audio_cues(window, audio)
        for name, value, reason in audio_cues:
            add(name, value, reason)

        starts_clean = _starts_clean(window)
        ends_clean = _ends_clean(window)
        if starts_clean and ends_clean:
            add("clean_boundaries", 1.2, "początek i koniec na naturalnych granicach wypowiedzi")
        elif ends_clean:
            add("clean_end", 0.5, "koniec na granicy wypowiedzi")
        else:
            add("boundary_penalty", -0.8, "fragment kończy się w połowie myśli")
        if not starts_clean:
            add("start_penalty", -0.5, "początek może być ciągiem poprzedniej wypowiedzi")
        if _context_dependent(window):
            add("context_dependency_penalty", -0.7, "fragment zakłada wcześniejszy kontekst")

        if density >= 1.0:
            add("speech_density", min(1.0, density / 3.0), "większa gęstość wypowiedzi")

        question = _question_in_window(window)
        punctuation_energy = text.count("!") + text.count("?")
        contrast = _count_words(all_words, CONTRAST_WORDS)
        story_sequence = _count_words(all_words, STORY_WORDS)
        if _phrase_present(text, STORY_PHRASES):
            story_sequence += 1
        absolute = _count_words(all_words, ABSOLUTE_WORDS)
        personal = _count_words(all_words, PERSONAL_WORDS)
        hype = _count_words(all_words, HYPE_WORDS)
        humor_words = _count_words(all_words, HUMOR_WORDS) or bool(_LAUGHTER_RE.search(text))
        conflict = _count_words(all_words, CONFLICT_WORDS)
        direct_address = _count_words(all_words, DIRECT_ADDRESS_WORDS)
        resolution = _resolution_in_window(window)
        answer = question and resolution
        evidence = _has_evidence(text) or resolution or audio_reaction
        punchline = _punchline(window, punctuation_energy, audio_reaction)

        if punctuation_energy:
            add("punctuation_energy", min(1.0, punctuation_energy * 0.2), "heurystyczna emocja w interpunkcji")
        if question:
            add(
                "hook_question",
                1.3 if answer else 0.5,
                "pytanie z rozwiązaniem w klipie" if answer else "pytanie bez potwierdzonego rozwiązania",
            )
        if answer:
            add("answer_in_clip", 0.6, "klip zawiera pytanie i odpowiedź")
        if resolution:
            add("resolution", 0.6, "klip domyka wynik albo rozwiązanie")
        if punchline:
            add("punchline", 0.9, "krótka puenta po dłuższym wstępie")

        if hype:
            if evidence:
                add("hype_supported", 0.3, "mocne słowa poparte konkretem")
            else:
                add("hype_without_evidence_penalty", -0.5, "mocne słowa bez konkretu")
        if "wait" in all_words:
            if contrast or resolution:
                add("correction_turn", 0.5, "zwrot lub korekta po wait")
            else:
                add("wait_without_turn_penalty", -0.3, "wait bez zwrotu akcji")

        hook_score = 0.0
        if question and answer:
            hook_score += 1.4
        elif question:
            hook_score += 0.5
        if contrast and evidence:
            hook_score += 0.8
        if direct_address and question:
            hook_score += 0.4
        if first and starts_clean and first.duration <= settings.hook_seconds:
            hook_score += 0.3
        if len(hook_words) <= 14 and evidence:
            hook_score += 0.3
        hook_score = min(hook_score, 2.6)

        humor_score = 0.0
        if humor_words:
            add("humor_signal", 1.0, "sygnał humoru w transkrypcji (heurystyka)")
            humor_score += 1.0
        if punchline and _setup_word_count(window) >= 8:
            humor_score += 1.0
        if punchline and audio_reaction:
            humor_score += 0.5
        if punctuation_energy >= 2 and last and len(words(last.text)) <= 12:
            humor_score += 0.3
        humor_score = min(humor_score, 2.5)

        emotion_score = 0.0
        if personal:
            emotion_score += 1.1
        if punctuation_energy:
            emotion_score += 0.35
        if _phrase_present(text, STAKE_PHRASES):
            emotion_score += 0.4
        if audio_reaction:
            emotion_score += 0.25
        emotion_score = min(emotion_score, 2.0)

        surprise_score = 0.0
        if contrast and evidence:
            surprise_score += 1.2
        elif contrast:
            surprise_score += 0.6
        if _phrase_present(text, SURPRISE_PHRASES):
            surprise_score += 0.8
        if question and resolution and contrast:
            surprise_score += 0.5
        if "wait" in all_words and (contrast or resolution):
            surprise_score += 0.4
        surprise_score = min(surprise_score, 2.5)

        story_score = 0.0
        if story_sequence >= 2 and len(window.utterances) >= 3:
            story_score += 1.0
        if resolution:
            story_score += 0.9
        if starts_clean and ends_clean:
            story_score += 0.3
        if duration >= 25 and sentence_count(text) >= 3:
            story_score += 0.3
        story_score = min(story_score, 2.6)

        controversy_score = 0.0
        if conflict:
            controversy_score += 1.2
        if absolute and contrast:
            controversy_score += 0.8
        if _phrase_present(text, CONFLICT_PHRASES):
            controversy_score += 0.7
        if question and conflict:
            controversy_score += 0.4
        controversy_score = min(controversy_score, 2.5)

        categories = {
            "hook": hook_score,
            "humor": humor_score,
            "emotion": emotion_score,
            "surprise": surprise_score,
            "story": story_score,
            "controversy": controversy_score,
        }
        category = max(categories, key=lambda key: categories[key])
        category_value = categories[category]
        if category_value <= 0:
            category = "story"
        add("category_" + category, category_value, "dominujący heurystyczny sygnał: " + category)

        score = 1.2 + sum(contribution.value for contribution in contributions)
        score = max(0.0, min(10.0, score))
        reasons = [
            contribution.reason
            for contribution in sorted(contributions, key=lambda item: item.value, reverse=True)
            if contribution.value > 0
        ]
        reason = "; ".join(reasons[:4]) if reasons else "spójny fragment bez wyraźnego heurystycznego hooka"
        return ScoreResult(
            score=score,
            category=category,
            reason=reason,
            reasons=reasons,
            contributions=contributions,
        )
