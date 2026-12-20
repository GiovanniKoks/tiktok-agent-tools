from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..config import ConfigError, load_config
from ..console import configure_console_encoding
from .finder import ClipFinder
from .io import ClipFinderInputError, candidates_to_json, load_audio_signals, load_scene_evidence, load_transcript, write_json
from .models import FinderSettings


def eprint(msg: str) -> None:
    print(msg, file=sys.stderr)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Etap 2: AI Clip Finder znajduje najlepsze fragmenty nagrania na podstawie transkrypcji."
    )
    p.add_argument("--transcript", required=True, help="Plik JSON z transkrypcją z Etapu 1.")
    p.add_argument("--audio-signals", help="Opcjonalny JSON z ciszą i głośnością.")
    p.add_argument("--scene-evidence", help="JSON z lokalnie wykrytymi wydarzeniami obrazu/dźwięku; może działać bez transkrypcji.")
    p.add_argument("--output", default="output/clip_finder/candidates.json", help="Gdzie zapisać wyniki JSON.")
    p.add_argument("--config", help="Opcjonalny config.yaml z ustawieniami highlights.")
    p.add_argument("--min-seconds", type=float, help="Minimalna długość klipu (domyślnie 15).")
    p.add_argument("--max-seconds", type=float, help="Maksymalna długość klipu (domyślnie 60).")
    p.add_argument("--top-k", type=int, help="Liczba propozycji (domyślnie 3).")
    p.add_argument("--language", help="Nadpisanie języka z transkrypcji, np. en, es, de. Nie ustawia polskiego domyślnie.")
    return p.parse_args(argv)


def _settings_from_args(args: argparse.Namespace) -> FinderSettings:
    values: dict[str, float | int] = {
        "min_seconds": 15.0,
        "max_seconds": 60.0,
        "top_k": 3,
    }
    if args.config:
        try:
            cfg = load_config(args.config)
            h = cfg.highlights
            values["min_seconds"] = float(h.get("min_seconds", 15.0))
            values["max_seconds"] = float(h.get("max_seconds", 60.0))
            values["top_k"] = h.get("target_clips_per_day", 3)
        except ConfigError as e:
            raise ClipFinderInputError(f"Cannot load config: {e}") from e

    if args.min_seconds is not None:
        values["min_seconds"] = float(args.min_seconds)
    if args.max_seconds is not None:
        values["max_seconds"] = float(args.max_seconds)
    if args.top_k is not None:
        values["top_k"] = int(args.top_k)
    return FinderSettings(**values)


def main(argv: list[str] | None = None) -> int:
    configure_console_encoding()
    args = parse_args(argv)
    try:
        settings = _settings_from_args(args)
        segments, language, source_file = load_transcript(args.transcript)
        if args.language:
            language = args.language.strip() or language
        audio = load_audio_signals(args.audio_signals)
        scene_evidence = load_scene_evidence(args.scene_evidence)
        candidates = ClipFinder(settings=settings).find(
            segments, language=language, audio_signals=audio, scene_evidence=scene_evidence
        )
        payload = candidates_to_json(
            candidates,
            language=language,
            settings=settings,
            source_file=source_file,
            audio_signals_used=audio.available or any(item.category == "audio" for item in scene_evidence),
        )
        output = write_json(args.output, payload)
    except (ClipFinderInputError, ConfigError, OSError, ValueError) as e:
        eprint(f"[CLIP FINDER ERROR] {e}")
        return 2

    print(f"Language: {language}")
    print(f"Scene evidence: {len(scene_evidence)}")
    print(f"Candidates: {len(candidates)}")
    for item in candidates:
        print(f"  {item.start:6.1f}-{item.end:6.1f}s  {item.score:4.1f}  {item.category:11s}  {item.hook[:70]}")
    print(f"Saved: {Path(output).resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
