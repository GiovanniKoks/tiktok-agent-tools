from __future__ import annotations

import argparse
import os
import sys
import tempfile
from pathlib import Path

from tiktok_agent_tools.console import configure_console_encoding
from tiktok_agent_tools.render import RenderError, render_clip, transcription_json_to_ass


def main(argv: list[str] | None = None) -> int:
    configure_console_encoding()
    parser = argparse.ArgumentParser(description="Render a selected clip as vertical 9:16 MP4 using local FFmpeg.")
    parser.add_argument("--input", required=True, help="Source video path")
    parser.add_argument("--output", required=True, help="Output MP4 path")
    parser.add_argument("--start", required=True, type=float, help="Start time in seconds")
    parser.add_argument("--end", required=True, type=float, help="End time in seconds")
    captions = parser.add_mutually_exclusive_group()
    captions.add_argument("--subtitles", help="Optional SRT/ASS subtitle file to burn into the video")
    captions.add_argument("--word-captions-json", help="Etap 1 transcription JSON; generate word-synced ASS captions automatically")
    parser.add_argument("--width", type=int, default=1080)
    parser.add_argument("--height", type=int, default=1920)
    parser.add_argument("--preset", default="veryfast", choices=["ultrafast", "superfast", "veryfast", "faster", "fast", "medium"])
    parser.add_argument("--crf", type=int, default=23)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)

    temporary_ass: Path | None = None
    try:
        subtitle_path = args.subtitles
        if args.word_captions_json:
            output_path = Path(args.output)
            sidecar_path = output_path.with_suffix(".ass")

            # Check both destinations before creating anything. Never replace an
            # existing sidecar until FFmpeg has successfully rendered the video.
            if output_path.exists() and not args.overwrite:
                raise FileExistsError(f"Output already exists: {output_path}. Set --overwrite to replace it.")
            if sidecar_path.exists() and not args.overwrite:
                raise FileExistsError(f"Caption file already exists: {sidecar_path}. Set --overwrite to replace it.")

            output_path.parent.mkdir(parents=True, exist_ok=True)
            descriptor, temporary_name = tempfile.mkstemp(
                prefix=f".{sidecar_path.stem}.",
                suffix=".tmp.ass",
                dir=str(output_path.parent),
            )
            os.close(descriptor)
            temporary_ass = Path(temporary_name)

            ass = transcription_json_to_ass(
                args.word_captions_json,
                clip_start=args.start,
                clip_end=args.end,
                width=args.width,
                height=args.height,
            )
            if "Dialogue:" not in ass:
                raise ValueError("Transcription JSON contains no valid word timestamps for this clip.")
            temporary_ass.write_text(ass, encoding="utf-8")
            subtitle_path = str(temporary_ass)

        result = render_clip(
            args.input,
            args.output,
            args.start,
            args.end,
            subtitles=subtitle_path,
            width=args.width,
            height=args.height,
            preset=args.preset,
            crf=args.crf,
            overwrite=args.overwrite,
        )

        if temporary_ass is not None:
            os.replace(temporary_ass, Path(args.output).with_suffix(".ass"))
            temporary_ass = None
    except (ValueError, FileNotFoundError, FileExistsError, RenderError, OSError) as exc:
        print(f"[RENDER ERROR] {exc}", file=sys.stderr)
        return 2
    finally:
        if temporary_ass is not None:
            temporary_ass.unlink(missing_ok=True)

    print(f"Rendered: {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
