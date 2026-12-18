from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from tiktok_agent_tools.config import ConfigError, load_config
from tiktok_agent_tools.highlights import highlights_to_json, select_highlights
from tiktok_agent_tools.ingest import IngestError, import_videos
from tiktok_agent_tools.transcribe import save_transcription, transcribe_file


def eprint(msg: str) -> None:
    print(msg, file=sys.stderr)


def resolve_effective_language(
    configured: str | None, cli_language: str | None
) -> tuple[str | None, str]:
    """Return language code for Whisper and the effective mode for the manifest."""
    if cli_language is None:
        return configured, "manual" if configured else "auto"
    code = cli_language.strip()
    if not code or code.lower() == "auto":
        return None, "auto"
    return code, "manual"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Etap 1: import lokalnych wideo, transkrypcja (faster-whisper CPU), SRT+JSON, propozycje fragmentow."
    )
    p.add_argument("--config", default="config.yaml", help="Sciezka do config.yaml (domyslnie: config.yaml)")
    p.add_argument("--input", help="Plik lub folder z wideo (.mp4/.mov/.mkv). Nadpisuje paths.input_dir z config.")
    p.add_argument("--output-dir", help="Folder wyjsciowy. Nadpisuje paths.output_dir z config.")
    p.add_argument("--work-dir", help="Folder roboczy. Nadpisuje paths.work_dir z config.")
    p.add_argument("--language", help="Kod jezyka (np. en, pl, es) lub 'auto'. Nadpisuje config.")
    p.add_argument("--model", help="Model faster-whisper (np. tiny, base, small, medium). Nadpisuje config.")
    p.add_argument("--compute-type", help="Typ obliczen CPU (np. int8, int8_float16, float32). Nadpisuje config.")
    p.add_argument("--min-seconds", type=float, help="Minimalna dlugosc propozycji klipu.")
    p.add_argument("--max-seconds", type=float, help="Maksymalna dlugosc propozycji klipu.")
    p.add_argument("--top-k", type=int, help="Liczba proponowanych fragmentow na wideo.")
    p.add_argument("--no-copy", action="store_true", help="Nie kopiuj plikow do work/; uzyj oryginalnych sciezek.")
    p.add_argument("--skip-transcription", action="store_true", help="Tylko import/analiza wejscia (debug).")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    try:
        cfg = load_config(args.config)
    except ConfigError as e:
        eprint(f"[CONFIG ERROR] {e}")
        return 2

    input_path = args.input or str(cfg.input_dir)
    output_dir = Path(args.output_dir or cfg.output_dir)
    work_dir = Path(args.work_dir or cfg.work_dir)

    lang, language_mode = resolve_effective_language(cfg.resolved_language(), args.language)

    t = cfg.transcription
    model = args.model or str(t.get("model", "small"))
    compute_type = args.compute_type or str(t.get("compute_type", "int8"))
    device = str(t.get("device", "cpu"))
    beam_size = int(t.get("beam_size", 5))
    vad_filter = bool(t.get("vad_filter", True))

    h = cfg.highlights
    min_s = float(args.min_seconds if args.min_seconds is not None else h.get("min_seconds", 20))
    max_s = float(args.max_seconds if args.max_seconds is not None else h.get("max_seconds", 45))
    top_k = int(args.top_k if args.top_k is not None else h.get("target_clips_per_day", 3))
    keywords = list(h.get("prefer_keywords", []) or [])

    if min_s <= 0 or max_s <= 0 or min_s > max_s:
        eprint("[INPUT ERROR] Invalid clip length. Set min_seconds <= max_seconds and > 0.")
        return 2

    try:
        items = import_videos(input_path, work_dir=work_dir, copy_files=not args.no_copy)
    except IngestError as e:
        eprint(f"[INPUT ERROR] {e}")
        return 2

    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "config": str(Path(args.config).resolve()),
        "input": str(Path(input_path).resolve()),
        "output_dir": str(output_dir.resolve()),
        "work_dir": str(work_dir.resolve()),
        "language_mode": language_mode,
        "language": lang or "auto",
        "model": model,
        "device": device,
        "compute_type": compute_type,
        "results": [],
        "errors": [],
    }

    print(f"Found videos: {len(items)}")
    for item in items:
        print(f"\n==> {item.source_path}")
        if args.skip_transcription:
            manifest["results"].append({"source": item.to_dict(), "skipped": True})
            continue
        try:
            result = transcribe_file(
                item.imported_path,
                model_name=model,
                device=device,
                compute_type=compute_type,
                language=lang,
                beam_size=beam_size,
                vad_filter=vad_filter,
            )
            base = Path(item.imported_path).stem
            per_video_dir = output_dir / base
            saved = save_transcription(result, per_video_dir, basename=base)
            highlights = select_highlights(
                result.segments,
                min_seconds=min_s,
                max_seconds=max_s,
                top_k=top_k,
                keywords=keywords,
            )
            highlights_path = per_video_dir / f"{base}.highlights.json"
            highlights_path.write_text(json.dumps(highlights_to_json(highlights), ensure_ascii=False, indent=2), encoding="utf-8")

            record = {
                "source": item.to_dict(),
                "detected_language": result.language,
                "language_probability": round(result.language_probability, 4),
                "duration_seconds": round(result.duration, 3),
                "transcript_json": saved["json"],
                "transcript_srt": saved["srt"],
                "highlights_json": str(highlights_path.resolve()),
                "highlights": [h.to_dict() for h in highlights],
            }
            manifest["results"].append(record)
            print(f"   language: {result.language} (p={result.language_probability:.2f})")
            print(f"   saved: {saved['srt']}")
            print(f"   saved: {saved['json']}")
            print(f"   highlight candidates: {len(highlights)} -> {highlights_path}")
        except Exception as e:  # noqa: BLE001
            err = {"source": item.source_path, "error": str(e)}
            manifest["errors"].append(err)
            eprint(f"[ERROR] {item.source_path}: {e}")
            eprint("        Check that the file is valid and FFmpeg/faster-whisper are installed.")

    manifest_path = output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nManifest: {manifest_path.resolve()}")

    if manifest["errors"] and not manifest["results"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
