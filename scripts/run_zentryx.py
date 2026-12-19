from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from tiktok_agent_tools.clip_finder import ClipFinder
from tiktok_agent_tools.clip_finder.io import candidates_to_json
from tiktok_agent_tools.clip_finder.models import FinderSettings
from tiktok_agent_tools.config import ConfigError, load_config
from tiktok_agent_tools.ingest import IngestError, import_videos
from tiktok_agent_tools.qa import inspect_clip
from tiktok_agent_tools.render import render_clip
from tiktok_agent_tools.transcribe import save_transcription, transcribe_file
from tiktok_agent_tools.transcribe.whisper import Segment, segments_to_srt


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="ZENTRYX AI: import, transcribe, find clips, render vertical videos and run technical QA."
    )
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--input", help="Video file or folder; defaults to paths.input_dir.")
    parser.add_argument("--output-dir")
    parser.add_argument("--work-dir")
    parser.add_argument("--language", help="Language code or 'auto'.")
    parser.add_argument("--model")
    parser.add_argument("--compute-type")
    parser.add_argument("--min-seconds", type=float)
    parser.add_argument("--max-seconds", type=float)
    parser.add_argument("--top-k", type=int)
    parser.add_argument("--no-copy", action="store_true")
    parser.add_argument("--skip-transcription", action="store_true",
                        help="Reuse existing per-video transcript JSON instead of running Whisper.")
    parser.add_argument("--skip-render", action="store_true", help="Only transcribe and select clips.")
    parser.add_argument("--overwrite", action="store_true", help="Replace existing rendered MP4/ASS files.")
    parser.add_argument("--width", type=int)
    parser.add_argument("--height", type=int)
    parser.add_argument("--preset",
                        choices=["ultrafast", "superfast", "veryfast", "faster", "fast", "medium"])
    parser.add_argument("--crf", type=int)
    parser.add_argument("--face-model", help="Optional local YuNet ONNX model path for tracked 9:16 framing.")
    return parser.parse_args(argv)


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _segments_from_json(path: Path) -> tuple[list[Segment], str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("segments"), list):
        raise ValueError(f"Transcript JSON must contain a segments list: {path}")
    segments: list[Segment] = []
    for index, row in enumerate(data["segments"]):
        if not isinstance(row, dict):
            raise ValueError(f"Transcript segment {index} must be an object.")
        segments.append(Segment(
            start=float(row["start"]), end=float(row["end"]),
            text=str(row.get("text", "")), words=row.get("words"),
        ))
    return segments, str(data.get("language") or "unknown")


def _render_candidate(source: Path, transcript_json: Path, transcript_srt: Path,
                      candidate, target: Path, args: argparse.Namespace,
                      tracking_observations=None) -> dict:
    crop_filter = None
    captions_format = None
    sidecar = None
    if tracking_observations:
        try:
            from tiktok_agent_tools.render.tracked_crop import build_tracked_crop_filter
            crop_filter = build_tracked_crop_filter(
                source, tracking_observations, clip_start=candidate.start,
                clip_end=candidate.end, output_width=args.width, output_height=args.height,
            )
        except (ValueError, RuntimeError, OSError) as exc:
            print(f"      [FRAMING] tracked crop unavailable; using center crop: {exc}")
    if target.exists() and not args.overwrite:
        raise FileExistsError(f"Output already exists: {target}. Use --overwrite to replace it.")
    # Prefer word-synchronised karaoke captions. Fall back to segment-level SRT
    # when the transcription backend did not return word timestamps.
    from tiktok_agent_tools.render import transcription_json_to_ass
    ass = transcription_json_to_ass(
        transcript_json, clip_start=candidate.start, clip_end=candidate.end,
        width=args.width, height=args.height,
    )
    if "Dialogue:" in ass:
        # Publish the ASS sidecar only after FFmpeg successfully renders the clip.
        import os
        import tempfile
        sidecar = target.with_suffix(".ass")
        captions_format = "ass"
        if sidecar.exists() and not args.overwrite:
            raise FileExistsError(f"Caption file already exists: {sidecar}. Use --overwrite to replace it.")
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix=f".{sidecar.stem}.", suffix=".tmp.ass", dir=str(target.parent))
        os.close(fd)
        temp_ass = Path(temp_name)
        try:
            temp_ass.write_text(ass, encoding="utf-8")
            rendered = render_clip(
                source, target, candidate.start, candidate.end, subtitles=temp_ass,
                width=args.width, height=args.height, preset=args.preset, crf=args.crf,
                overwrite=args.overwrite, crop_filter=crop_filter,
            )
            os.replace(temp_ass, sidecar)
        finally:
            temp_ass.unlink(missing_ok=True)
    else:
        # SRT timestamps must be relative to the rendered clip, not the full source.
        # Shift and trim segment captions before burning them into the selected range.
        import os
        import tempfile
        segments, _ = _segments_from_json(transcript_json)
        clipped = [
            Segment(
                start=max(segment.start, candidate.start) - candidate.start,
                end=min(segment.end, candidate.end) - candidate.start,
                text=segment.text,
            )
            for segment in segments
            if segment.end > candidate.start and segment.start < candidate.end
        ]
        srt_text = segments_to_srt(clipped)
        temp_srt: Path | None = None
        sidecar = target.with_suffix(".srt")
        if srt_text.strip():
            captions_format = "srt"
            if sidecar.exists() and not args.overwrite:
                raise FileExistsError(f"Caption file already exists: {sidecar}. Use --overwrite to replace it.")
            target.parent.mkdir(parents=True, exist_ok=True)
            fd, temp_name = tempfile.mkstemp(prefix=f".{sidecar.stem}.", suffix=".tmp.srt", dir=str(target.parent))
            os.close(fd)
            temp_srt = Path(temp_name)
            temp_srt.write_text(srt_text, encoding="utf-8")
        try:
            rendered = render_clip(
                source, target, candidate.start, candidate.end, subtitles=temp_srt,
                width=args.width, height=args.height, preset=args.preset, crf=args.crf,
                overwrite=args.overwrite, crop_filter=crop_filter,
            )
            if temp_srt is not None:
                os.replace(temp_srt, sidecar)
        finally:
            if temp_srt is not None:
                temp_srt.unlink(missing_ok=True)
    report = inspect_clip(
        rendered, expected_width=args.width, expected_height=args.height,
        expected_duration=candidate.duration, duration_tolerance=1.0,
    )
    return {
        "video": str(rendered.resolve()),
        "qa_passed": report.passed,
        "qa_issues": [{"code": issue.code, "message": issue.message} for issue in report.issues],
        "duration_seconds": report.duration,
        "width": report.width,
        "height": report.height,
        "video_codec": report.video_codec,
        "audio_codec": report.audio_codec,
        "captions_file": str(sidecar.resolve()) if sidecar is not None and sidecar.is_file() else None,
        "captions_format": captions_format if sidecar is not None and sidecar.is_file() else None,
    }


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        cfg = load_config(args.config)
        input_path = args.input or str(cfg.input_dir)
        output_dir = Path(args.output_dir or cfg.output_dir)
        work_dir = Path(args.work_dir or cfg.work_dir)
        configured_language = cfg.resolved_language()
    except (ConfigError, OSError, ValueError) as exc:
        print(f"[CONFIG ERROR] {exc}", file=sys.stderr)
        return 2

    language = configured_language
    if args.language is not None:
        language = None if args.language.strip().lower() in {"", "auto"} else args.language.strip()

    transcription = cfg.transcription
    highlights = cfg.highlights
    render_config = cfg.raw.get("render", {})
    args.width = int(args.width if args.width is not None else render_config.get("width", 1080))
    args.height = int(args.height if args.height is not None else render_config.get("height", 1920))
    args.preset = args.preset or str(render_config.get("preset", "medium"))
    args.crf = int(args.crf if args.crf is not None else render_config.get("crf", 18))
    settings = FinderSettings(
        min_seconds=float(args.min_seconds if args.min_seconds is not None else highlights.get("min_seconds", 20)),
        max_seconds=float(args.max_seconds if args.max_seconds is not None else highlights.get("max_seconds", 45)),
        top_k=int(args.top_k if args.top_k is not None else highlights.get("target_clips_per_day", 3)),
    )
    if args.width <= 0 or args.height <= 0 or args.width % 2 or args.height % 2:
        print("[INPUT ERROR] Output dimensions must be positive even numbers.", file=sys.stderr)
        return 2
    if not 0 <= args.crf <= 51:
        print("[INPUT ERROR] CRF must be between 0 and 51.", file=sys.stderr)
        return 2

    try:
        items = import_videos(input_path, work_dir=work_dir, copy_files=not args.no_copy)
    except (IngestError, OSError) as exc:
        print(f"[INPUT ERROR] {exc}", file=sys.stderr)
        return 2

    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "application": "ZENTRYX AI",
        "input": str(Path(input_path).resolve()),
        "output_dir": str(output_dir.resolve()),
        "settings": {
            "language": language or "auto",
            "model": args.model or transcription.get("model", "small"),
            "compute_type": args.compute_type or transcription.get("compute_type", "int8"),
            "min_seconds": settings.min_seconds,
            "max_seconds": settings.max_seconds,
            "top_k": settings.top_k,
            "render": not args.skip_render,
            "resolution": f"{args.width}x{args.height}",
            "crf": args.crf,
            "preset": args.preset,
        },
        "videos": [],
        "errors": [],
        "qa_failures": [],
    }

    print(f"ZENTRYX AI | videos: {len(items)}")
    for item in items:
        source = Path(item.imported_path)
        video_dir = output_dir / source.stem
        transcript_json = video_dir / f"{source.stem}.json"
        transcript_srt = video_dir / f"{source.stem}.srt"
        record = {"source": item.to_dict(), "transcript_json": str(transcript_json.resolve())}
        try:
            if not args.skip_transcription:
                result = transcribe_file(
                    source,
                    model_name=args.model or str(transcription.get("model", "small")),
                    device="cpu",
                    compute_type=args.compute_type or str(transcription.get("compute_type", "int8")),
                    language=language,
                    beam_size=int(transcription.get("beam_size", 5)),
                    vad_filter=bool(transcription.get("vad_filter", True)),
                    word_timestamps=True,
                )
                saved = save_transcription(result, video_dir, basename=source.stem)
                transcript_json, transcript_srt = Path(saved["json"]), Path(saved["srt"])
                detected_language = result.language
            else:
                if not transcript_json.is_file():
                    raise FileNotFoundError(
                        f"Existing transcript JSON not found for {source.name} in {video_dir}. "
                        "Run without --skip-transcription first."
                    )
                existing_segments, detected_language = _segments_from_json(transcript_json)
                if not transcript_srt.is_file():
                    transcript_srt.parent.mkdir(parents=True, exist_ok=True)
                    transcript_srt.write_text(segments_to_srt(existing_segments), encoding="utf-8")

            segments, transcript_language = _segments_from_json(transcript_json)
            detected_language = detected_language or transcript_language
            candidates = ClipFinder(settings=settings).find(segments, language=detected_language)
            candidates_path = video_dir / f"{source.stem}.candidates.json"
            _write_json(candidates_path, candidates_to_json(
                candidates, language=detected_language, settings=settings,
                source_file=str(source.resolve()), audio_signals_used=False,
            ))
            record.update({
                "language": detected_language,
                "transcript_json": str(transcript_json.resolve()),
                "transcript_srt": str(transcript_srt.resolve()),
                "candidates_json": str(candidates_path.resolve()),
                "candidate_count": len(candidates),
                "clips": [],
            })
            print(f"  {source.name}: transcript OK | candidates: {len(candidates)}")
            tracking_observations = None
            if args.face_model and not args.skip_render:
                try:
                    from tiktok_agent_tools.render import track_faces_in_video
                    print("  [FRAMING] Detecting and tracking faces for smart 9:16 framing…")
                    tracking_observations = track_faces_in_video(
                        source, args.face_model, sample_interval=0.5, detect_every=3,
                        max_samples=5000,
                    )
                    print(f"  [FRAMING] Tracking observations: {len(tracking_observations)}")
                    record["framing"] = "face_tracking" if tracking_observations else "center_crop_fallback"
                except Exception as exc:
                    print(f"  [FRAMING] Face tracking unavailable; using center crop: {exc}")
                    record["framing"] = "center_crop_fallback"
            else:
                record["framing"] = "center_crop"

            if not args.skip_render:
                for index, candidate in enumerate(candidates, start=1):
                    filename = f"clip_{index:02d}_{int(candidate.start):04d}s.mp4"
                    target = video_dir / "clips" / filename
                    rendered = _render_candidate(source, transcript_json, transcript_srt, candidate, target, args, tracking_observations)
                    clip_record = {
                        "index": index,
                        "start": candidate.start,
                        "end": candidate.end,
                        "score": candidate.score,
                        "category": candidate.category,
                        "title": candidate.title,
                        "summary": candidate.summary,
                        "metadata_confidence": candidate.metadata_confidence,
                        **rendered,
                    }
                    record["clips"].append(clip_record)
                    if not rendered["qa_passed"]:
                        manifest["qa_failures"].append({
                            "source": str(source), "video": rendered["video"],
                            "issues": rendered["qa_issues"],
                        })
                    print(f"    clip {index}: {'QA PASS' if rendered['qa_passed'] else 'QA FAIL'} -> {target}")
            manifest["videos"].append(record)
        except Exception as exc:  # Keep processing other source files; report every failure.
            manifest["errors"].append({"source": str(source), "error": str(exc)})
            print(f"  [ERROR] {source.name}: {exc}", file=sys.stderr)

    manifest_path = output_dir / "zentryx_manifest.json"
    _write_json(manifest_path, manifest)
    print(f"Manifest: {manifest_path.resolve()}")
    if manifest["errors"] or manifest["qa_failures"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
