from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any, Iterable

from ..transcribe.whisper import Segment


@dataclass
class Highlight:
    start: float
    end: float
    duration: float
    score: float
    text: str
    reasons: list[str]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["start"] = round(self.start, 3)
        d["end"] = round(self.end, 3)
        d["duration"] = round(self.duration, 3)
        d["score"] = round(self.score, 3)
        return d


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _words(text: str) -> list[str]:
    return re.findall(r"[\w']+", text.lower(), flags=re.UNICODE)


DEFAULT_HOOK_WORDS = {
    "how", "why", "secret", "mistake", "biggest", "best", "worst", "never", "always", "truth",
    "jak", "dlaczego", "sekret", "blad", "najwiekszy", "najlepszy", "najgorszy", "nigdy", "zawsze", "prawda",
    "como", "por", "secreto", "error", "mejor", "peor", "nunca", "siempre",
    "wie", "warum", "geheimnis", "fehler", "beste", "schlimmste", "nie", "immer",
}


def _build_windows(segments: list[Segment], min_s: float, max_s: float) -> list[dict[str, Any]]:
    windows: list[dict[str, Any]] = []
    n = len(segments)
    for i in range(n):
        start = segments[i].start
        parts: list[str] = []
        j = i
        while j < n:
            end = segments[j].end
            dur = end - start
            if dur > max_s and j > i:
                break
            parts.append(segments[j].text)
            if dur >= min_s:
                windows.append({
                    "start": start,
                    "end": end,
                    "duration": dur,
                    "text": _normalize(" ".join(parts)),
                    "seg_count": (j - i + 1),
                })
            j += 1
    return windows


def _score_window(win: dict[str, Any], keywords: list[str], avg_words_per_sec: float) -> tuple[float, list[str]]:
    text = win["text"]
    words = _words(text)
    wc = len(words)
    dur = max(float(win["duration"]), 0.1)
    wps = wc / dur
    reasons: list[str] = []
    score = 0.0

    density = min(wps / max(avg_words_per_sec, 1.0), 2.0)
    score += density * 2.0
    if density >= 0.9:
        reasons.append("good speech density")

    lowered = set(words[:12])
    hook_hits = [w for w in DEFAULT_HOOK_WORDS if w in lowered]
    if hook_hits:
        score += 1.5
        reasons.append("hook words")

    custom = [k.lower().strip() for k in keywords if k and k.strip()]
    custom_hits = [k for k in custom if k in text.lower()]
    if custom_hits:
        score += min(1.5, 0.5 * len(custom_hits))
        reasons.append("campaign keywords")

    punct = text.count("?") + text.count("!")
    if punct:
        score += min(0.8, 0.2 * punct)
        reasons.append("engaging punctuation")

    if 25 <= dur <= 40:
        score += 0.8
        reasons.append("ideal length")
    elif dur < 20 or dur > 55:
        score -= 0.5

    if wc < 20:
        score -= 1.0

    return score, reasons


def _overlaps(a: Highlight, b: Highlight, max_ratio: float = 0.35) -> bool:
    inter = max(0.0, min(a.end, b.end) - max(a.start, b.start))
    if inter <= 0:
        return False
    return inter / max(min(a.duration, b.duration), 0.1) > max_ratio


def select_highlights(
    segments: list[Segment],
    min_seconds: float = 20,
    max_seconds: float = 45,
    top_k: int = 3,
    keywords: list[str] | None = None,
) -> list[Highlight]:
    if not segments:
        return []
    min_seconds = max(5.0, float(min_seconds))
    max_seconds = max(min_seconds, float(max_seconds))
    top_k = max(1, int(top_k))
    keywords = keywords or []

    total_words = sum(len(_words(s.text)) for s in segments)
    total_dur = max((segments[-1].end - segments[0].start), 1.0)
    avg_wps = total_words / total_dur

    windows = _build_windows(segments, min_seconds, max_seconds)
    scored: list[Highlight] = []
    for win in windows:
        score, reasons = _score_window(win, keywords, avg_wps)
        scored.append(
            Highlight(
                start=float(win["start"]),
                end=float(win["end"]),
                duration=float(win["duration"]),
                score=score,
                text=str(win["text"]),
                reasons=reasons or ["speech segment"],
            )
        )

    scored.sort(key=lambda h: (h.score, h.duration), reverse=True)

    picked: list[Highlight] = []
    for cand in scored:
        if any(_overlaps(cand, p) for p in picked):
            continue
        picked.append(cand)
        if len(picked) >= top_k:
            break

    if not picked and segments:
        start = segments[0].start
        end = segments[-1].end
        text = _normalize(" ".join(s.text for s in segments))
        picked = [Highlight(start=start, end=end, duration=max(0.0, end - start), score=0.0, text=text, reasons=["fallback: full clip"])]

    return sorted(picked, key=lambda h: h.start)


def highlights_to_json(highlights: Iterable[Highlight]) -> dict[str, Any]:
    items = [h.to_dict() for h in highlights]
    return {"count": len(items), "highlights": items}
