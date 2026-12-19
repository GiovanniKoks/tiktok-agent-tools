from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Protocol

from ..transcribe.whisper import Segment
from .models import AudioSignals, CandidateWindow, FinderSettings, ScoreContribution, ScoreResult, Utterance

_WORD_RE = re.compile(r"[\w']+", re.UNICODE)
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?…])\s+")
_SENTENCE_END_RE = re.compile(r"[.!?…][\"'”’)]*\s*$")
_NUMBER_RE = re.compile(r"\d|zero|one|two|three|four|five|ten|percent|seconds?|minutes?|rounds?|kills?|sekund|rundy|zabójstw", re.I)
_CONTEXT_START = {"he","she","they","it","this","that","these","those","him","her","them","because","so","and","but","then","which","who","there","on","ona","oni","to","ten","ta","tam","bo","więc","ale","i","który","która","które","onże"}
_CONTINUATIONS = {"because","so","and","but","then","więc","ale","i","bo","wtedy","ponieważ","dlatego"}
_QUESTION_WORDS = {"how","why","what","when","who","where","jak","dlaczego","co","kto","gdzie"}
_CONTRAST = {"but","however","actually","instead","yet","though","ale","jednak","właściwie"}
_STORY = {"then","after","yesterday","first","next","afterwards","potem","wczoraj","najpierw","później"}
_CONFLICT = {"cheat","cheated","rigged","unfair","scam","oszustwo","oszukiwał","niesprawiedliwe","kłótnia"}
_PERSONAL = {"love","hate","afraid","scared","proud","angry","hurt","nervous","kocham","nienawidzę","boję","dumny","zły"}
_HUMOR_MARKERS = {"haha","hehe","hihi","lol","lmao","xd","śmiech","smiech","funny","joke","hilarious","śmieszne","żart"}
_HYPE = {"amazing","incredible","shocking","unbelievable","niesamowite","szokujące"}
_SURPRISE = {"no way","didn't expect","did not expect","never thought","i can't believe","nie wierzę","nie spodziewałem","nie spodziewałam"}
_STAKE = {"i quit","i tried","i thought","i failed","i won","i lost","rzuciłem","próbowałem","myślałem"}
_RESOLUTION = {"turns out","in the end","the reason was","because we","because the","which fixed","we fixed","that is why","the logs showed","actually worked","that actually worked","okazało się","w końcu","zadziałało","naprawiliśmy","rozwiązaniem było"}
_HUMOR_PHRASES = {"the joke is","just kidding","that was the plan","i call that","to był żart","ale ze mnie","let's go","lets go","holy","wow"}
_CONFLICT_PHRASES = {"you are wrong","i disagree","you cheated","that is unfair","nie zgadzam się","to oszustwo"}

def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()

def words(text: str) -> list[str]:
    return [w.lower() for w in _WORD_RE.findall(text)]

def sentence_count(text: str) -> int:
    return len([p for p in re.split(r"[.!?…]+", text) if p.strip()])

def _ends_sentence(text: str) -> bool:
    return bool(_SENTENCE_END_RE.search(text.strip()))

def _starts_new_thought(text: str) -> bool:
    clean = normalize_text(text)
    if not clean:
        return False
    first = words(clean)
    return bool(first) and (clean[0].isupper() or clean[0].isdigit() or first[0] in _QUESTION_WORDS)

def _phrase_present(text: str, phrases: set[str]) -> bool:
    lower = normalize_text(text).lower()
    return any((p in lower if " " in p else re.search(rf"\b{re.escape(p)}\b", lower)) for p in phrases)

def _has_evidence(text: str) -> bool:
    return bool(_NUMBER_RE.search(text))

def _count_words(tokens: list[str], vocabulary: set[str]) -> int:
    return sum(token in vocabulary for token in tokens)

def _is_question(text: str) -> bool:
    clean = normalize_text(text)
    token = words(clean)
    return "?" in clean and len(token) >= 4 or bool(token and token[0] in _QUESTION_WORDS and len(token) >= 5)

def _question_in_window(window: CandidateWindow) -> bool:
    return any(_is_question(u.text) for u in window.utterances[:2])

def _resolution_in_window(window: CandidateWindow) -> bool:
    if not window.utterances:
        return False
    # A single Whisper utterance can contain several complete sentences.
    tail = " ".join(u.text for u in window.utterances[-2:])
    # A bare outcome verb is not a resolution; require explanatory/causal context.
    return _phrase_present(tail, _RESOLUTION) or (_has_evidence(tail) and any(w in words(tail) for w in {"because","after","therefore","więc","ponieważ"}))

def _context_dependent(window: CandidateWindow) -> bool:
    if not window.utterances:
        return False
    first = words(window.utterances[0].text)
    if not first:
        return False
    leading = first[0] in _CONTEXT_START
    prev = normalize_text(window.prev_text or "")
    previous_open = bool(prev) and not _ends_sentence(prev)
    return leading or (previous_open and first[0] in _CONTINUATIONS)

def _starts_clean(window: CandidateWindow) -> bool:
    if not window.utterances or _context_dependent(window):
        return False
    first = window.utterances[0].text
    tokens = words(first)
    # Capitalization and punctuation alone do not prove independence.
    return len(tokens) >= 5 and (bool(_has_evidence(first)) or len(tokens) >= 8 or tokens[0] in _QUESTION_WORDS or bool(re.search(r"\b(I|we|my|our|the|a|an|this|chat)\b", first, re.I)))

def _ends_clean(window: CandidateWindow) -> bool:
    if not window.utterances:
        return False
    last = window.utterances[-1].text
    tokens = words(last)
    if _ends_sentence(last) and len(tokens) >= 4 and tokens[-1] not in _CONTINUATIONS:
        return True
    if len(tokens) <= 4 and len(window.utterances) >= 2 and _phrase_present(last, _HUMOR_PHRASES):
        return True
    next_text = normalize_text(window.next_text or "")
    return bool(next_text) and _starts_new_thought(next_text) and len(tokens) >= 5

def _setup_word_count(window: CandidateWindow) -> int:
    return sum(len(words(u.text)) for u in window.utterances[:-1])

def _punchline(window: CandidateWindow, punctuation_energy: int = 0, audio_reaction: bool = False) -> bool:
    if len(window.utterances) < 2:
        return False
    tail = window.utterances[-1].text
    return len(words(tail)) <= 12 and _setup_word_count(window) >= 10 and (
        _phrase_present(tail, _HUMOR_PHRASES) or _phrase_present(tail, _SURPRISE) or audio_reaction
    )

def _split_segment_text(text: str, start: float, end: float) -> list[tuple[float, float, str]]:
    parts = [p.strip() for p in _SENTENCE_SPLIT_RE.split(text) if p.strip()]
    if len(parts) <= 1:
        return [(start, end, text)]
    # Whisper segment timestamps are segment-level, not word-level. Proportional
    # splits are estimates only; callers mark the resulting utterances approximate.
    counts = [max(1, len(words(p))) for p in parts]
    total = sum(counts)
    span = max(0.0, end - start)
    cursor = start
    result = []
    for i, (part, count) in enumerate(zip(parts, counts)):
        part_end = end if i == len(parts) - 1 else cursor + span * count / total
        result.append((cursor, part_end, part))
        cursor = part_end
    return result

def _split_segment_words(seg: Segment) -> list[tuple[float, float, str]]:
    """Build sentence spans from real Whisper word timestamps."""
    if not seg.words:
        return []
    chunks: list[tuple[float, float, str]] = []
    current_text: list[str] = []
    current_start: float | None = None
    current_end = seg.start
    for word in seg.words:
        token = normalize_text(str(word.get("text", "")))
        if not token:
            continue
        if current_start is None:
            current_start = float(word["start"])
        current_end = float(word["end"])
        current_text.append(token)
        if _ends_sentence(token):
            chunks.append((current_start, current_end, normalize_text(" ".join(current_text))))
            current_text = []
            current_start = None
    if current_text and current_start is not None:
        chunks.append((current_start, current_end, normalize_text(" ".join(current_text))))
    return chunks


def build_utterances(segments: list[Segment], settings: FinderSettings) -> list[Utterance]:
    result: list[Utterance] = []
    current: Utterance | None = None
    for index, seg in enumerate(segments):
        clean = normalize_text(seg.text)
        if not clean:
            continue
        word_parts = _split_segment_words(seg)
        if word_parts:
            parts = word_parts
            approximate = False
        else:
            parts = _split_segment_text(clean, float(seg.start), float(seg.end))
            approximate = len(parts) > 1
        for a, b, part in parts:
            if current is None:
                current = Utterance(a, b, part, [index], 1, approximate)
                continue
            gap = a - current.end
            if gap > settings.max_gap_seconds or _ends_sentence(current.text) or len(words(current.text)) >= 24:
                result.append(current)
                current = Utterance(a, b, part, [index], 1, approximate)
            else:
                current.end = b
                current.text = normalize_text(current.text + " " + part)
                current.segment_indices.append(index)
                current.sentence_count += sentence_count(part)
                current.timestamps_approximate = current.timestamps_approximate or approximate
    if current is not None:
        result.append(current)
    return result

def build_windows(utterances: list[Utterance], settings: FinderSettings) -> list[CandidateWindow]:
    windows: list[CandidateWindow] = []
    seen: set[tuple[float, float]] = set()
    for i, first in enumerate(utterances):
        parts = [first]
        start, end = first.start, first.end
        def emit() -> None:
            duration = end - start
            key = (start, end)
            if settings.min_seconds <= duration <= settings.max_seconds and key not in seen:
                seen.add(key)
                nxt = i + len(parts)
                windows.append(CandidateWindow(start, end, normalize_text(" ".join(p.text for p in parts)),
                    parts[0].text[:180], list(parts), utterances[i-1].text if i else None,
                    utterances[nxt].text if nxt < len(utterances) else None))
        for following in utterances[i+1:]:
            if following.start - end > settings.max_gap_seconds * 2 or following.end - start > settings.max_seconds:
                break
            parts.append(following)
            end = following.end
            emit()
        emit()
    return windows

def text_similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, normalize_text(a).lower(), normalize_text(b).lower()).ratio()

def _clamped_level(value: float) -> float:
    return max(0.0, min(1.0, (value + 60.0) / 60.0 if value > 1.0 else value))

def _audio_cues(window: CandidateWindow, audio: AudioSignals) -> tuple[list[tuple[str, float, str]], bool]:
    if not audio.available:
        return [], False
    duration = max(window.duration, 0.1)
    # Merge overlapping silence intervals before measuring their coverage.
    # Otherwise overlapping detector windows can count the same silence twice.
    intervals = sorted(
        (max(window.start, s.start), min(window.end, s.end))
        for s in audio.silences
        if s.end > window.start and s.start < window.end
    )
    silence = 0.0
    if intervals:
        merged_start, merged_end = intervals[0]
        for start, end in intervals[1:]:
            if start <= merged_end:
                merged_end = max(merged_end, end)
            else:
                silence += merged_end - merged_start
                merged_start, merged_end = start, end
        silence += merged_end - merged_start
    ratio = min(1.0, silence / duration)
    levels = [(p.time, _clamped_level(p.level)) for p in audio.volume if window.start <= p.time <= window.end + 1.5]
    tail = window.start + duration * .75
    reaction = any(t >= tail and level >= .75 for t, level in levels)
    cues = []
    if any(level >= .75 for _, level in levels):
        cues.append(("volume_peak", .25, "wykryto wysoki poziom głośności; neutralny sygnał dynamiki"))
    if levels and max(v for _,v in levels) - min(v for _,v in levels) >= .25:
        cues.append(("volume_dynamic", .25, "zmiana dynamiki dźwięku"))
    if reaction:
        cues.append(("audio_reaction", .25, "wzrost głośności pod koniec; możliwa reakcja, nie rozpoznanie emocji"))
    if ratio > .25:
        cues.append(("silence_penalty", -min(1.5, ratio * 2), "długa cisza obniża ocenę"))
    return cues, reaction

class ClipScorer(Protocol):
    def score(self, window: CandidateWindow, language: str, audio: AudioSignals, settings: FinderSettings) -> ScoreResult: ...

class HeuristicScorer:
    """Deterministic transcript heuristic, not a trained AI or emotion detector."""
    def score(self, window: CandidateWindow, language: str, audio: AudioSignals, settings: FinderSettings) -> ScoreResult:
        del language
        c: list[ScoreContribution] = []
        def add(name: str, value: float, reason: str) -> None:
            if abs(value) > 1e-6:
                c.append(ScoreContribution(name, round(value, 4), reason))
        text = window.text
        tokens = words(text)
        first = window.utterances[0] if window.utterances else None
        clean_start, clean_end = _starts_clean(window), _ends_clean(window)
        if clean_start and clean_end: add("clean_boundaries", .8, "początek i koniec wyglądają na samodzielne")
        elif not clean_end: add("boundary_penalty", -.7, "zakończenie może urywać myśl")
        if not clean_start: add("start_penalty", -.6, "początek wymaga sprawdzenia kontekstu")
        if _context_dependent(window): add("context_dependency_penalty", -.7, "początek zawiera zależny referent lub łącznik")
        cues, reaction = _audio_cues(window, audio)
        for name, value, reason in cues: add(name, value, reason)

        question = _question_in_window(window)
        answer = question and _resolution_in_window(window)
        resolution = _resolution_in_window(window)
        evidence = _has_evidence(text)
        contrast = _count_words(tokens, _CONTRAST) > 0
        conflict = _count_words(tokens, _CONFLICT) > 0 or _phrase_present(text, _CONFLICT_PHRASES)
        personal = _count_words(tokens, _PERSONAL) > 0 or _phrase_present(text, _STAKE)
        humor = _count_words(tokens, _HUMOR_MARKERS) > 0 or _phrase_present(text, _HUMOR_PHRASES)
        surprise = _phrase_present(text, _SURPRISE) and (contrast or evidence or resolution)
        story = len(window.utterances) >= 3 and _count_words(tokens, _STORY) > 0 and resolution
        if question: add("hook_question", .25 if answer else -.15, "pytanie z odpowiedzią" if answer else "pytanie samo w sobie nie jest hookiem")
        if "?" in text or "!" in text: add("punctuation_energy", .01, "interpunkcja zapisana diagnostycznie; nie jest dowodem jakości")
        if answer: add("answer_in_clip", .65, "pytanie otrzymuje odpowiedź lub wyjaśnienie w klipie")
        if resolution: add("resolution", .7, "obecne wyjaśnienie lub domknięcie historii")
        punchline = _punchline(window, audio_reaction=reaction)
        if punchline: add("punchline", .8, "krótka puenta po rozwinięciu wypowiedzi")
        if _phrase_present(text, {"but wait","but then","jednak potem"}):
            add("narrative_turn", .15, "wykryto jawny zwrot narracji")
        if humor: add("humor_signal", 1.0, "tekst zawiera jawny sygnał żartu/śmiechu; heurystyka")
        if surprise: add("surprise_signal", .9, "zaskoczenie połączone z konkretnym zwrotem")
        if personal: add("emotion_signal", .65, "osobista stawka lub deklaracja; nie analiza głosu/twarzy")
        if conflict: add("controversy_signal", .9, "jawny konflikt lub spór w tekście")
        if story: add("story_signal", .8, "sekwencja zdarzeń z rozwiązaniem")
        if _count_words(tokens, _HYPE) and not (evidence or resolution):
            add("hype_without_evidence_penalty", -.7, "puste słowa hype bez konkretu")
        if "wait" in tokens and not (contrast or resolution):
            add("wait_without_turn_penalty", -.35, "wait bez wykrytego zwrotu")
        # A hook needs an identifiable subject/stake and a development/payoff;
        # punctuation, shortness and direct address never score on their own.
        topic = evidence or bool(re.search(r"\b(game|server|team|match|problem|plan|money|rank|gra|serwer|mecz)\b", text, re.I))
        hook = clean_start and topic and (answer or resolution or contrast) and len(tokens) >= 10
        if hook: add("hook_signal", 1.1, "jasny temat/stawka oraz rozwój lub payoff")
        scores = {
            "hook": 1.1 if hook else 0.0,
            "humor": 1.0 if humor else 0.0,
            "emotion": .65 if personal else 0.0,
            "surprise": .9 if surprise else 0.0,
            "story": .8 if story else 0.0,
            "controversy": .9 if conflict else 0.0,
        }
        category = max(scores, key=scores.get)
        if scores[category] == 0:
            category = "story"
            add("category_story", .01, "brak dominującej kategorii; neutralna etykieta domyślna")
        else:
            add("category_" + category, scores[category], "dominujący sygnał kategorii: " + category)
        score = max(0.0, min(10.0, 3.0 + sum(item.value for item in c)))
        reasons = [item.reason for item in sorted(c, key=lambda x: x.value, reverse=True) if item.value > 0]
        reason = "; ".join(reasons[:4]) or "brak mocnego sygnału jakości; wymaga ręcznej oceny"
        return ScoreResult(score, category, reason, reasons, c)
