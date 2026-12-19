from __future__ import annotations

import re

# Python's Unicode-aware character classes preserve accented and non-Latin words.
_WORDS = re.compile(r"[^\\W_][\\w'’-]*", re.UNICODE)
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

    # Keep the source language. This is extraction, not translation or summarization.
    sentences = [s.strip(" \\t-") for s in _SENTENCES.split(clean) if s.strip()]
    first = sentences[0] if sentences else clean
    words = _WORDS.findall(first)
    if words:
        title = " ".join(words[:8]).strip(" .,!?:;")
        if len(words) > 8:
            title += "..."
        title = _truncate_at_word_boundary(title, 72)
    else:
        title = "Clip highlight"

    summary = _truncate_at_word_boundary(first if (language or "").lower().startswith("en") else clean, 220)
    confidence = "medium" if (language or "").lower().startswith("en") and len(words) >= 5 else "low"
    return title, summary, confidence
