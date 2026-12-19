from __future__ import annotations

import re

_WORDS = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’-]*")
_SENTENCES = re.compile(r"(?<=[.!?])\\s+")


def _truncate_at_word_boundary(value: str, limit: int) -> str:
    """Keep generated metadata within a character limit without cutting a word."""
    if len(value) <= limit:
        return value
    shortened = value[:limit].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return shortened or value[:limit].rstrip()


def build_clip_metadata(transcript: str, language: str) -> tuple[str, str, str]:
    """Create conservative extractive metadata; never invent entities or translate."""
    clean = " ".join((transcript or "").split())
    if not clean:
        return "Clip highlight", "No transcript available.", "low"

    # A deterministic English-only extractive baseline. Non-English transcripts
    # keep a neutral title until a real local translation model is integrated.
    english = (language or "").lower().startswith("en")
    sentences = [s.strip(" \\t-") for s in _SENTENCES.split(clean) if s.strip()]
    first = sentences[0] if sentences else clean
    words = _WORDS.findall(first)
    if english and words:
        title = " ".join(words[:8]).strip(" .,!?:;")
        if len(words) > 8:
            title += "..."
        title = _truncate_at_word_boundary(title, 72)
        confidence = "medium" if len(words) >= 5 else "low"
        summary = _truncate_at_word_boundary(first, 220)
    else:
        title = "Clip highlight"
        summary = _truncate_at_word_boundary(clean, 220)
        confidence = "low"
    return title, summary, confidence
