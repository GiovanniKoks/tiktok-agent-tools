from __future__ import annotations

import argparse
import sys
from pathlib import Path

from tiktok_agent_tools.console import configure_console_encoding
from tiktok_agent_tools.render import RenderError, render_clip


def main(argv: list[str] | None = None) -> int:
    configure_console_encoding()
    parser = argparse.ArgumentParser(description="Render a selected clip as vertical 9:16 MP4 using local FFmpeg.")
    parser.add_argument("--input", required=True, help="Source video path")
    parser.add_argument("--output", required=True, help="Output MP4 path")
    parser.add_argument("--start", required=True, type=float, help="Start time in seconds")
    parser.add_argument("--end", required=True, type=float, help="End time in seconds")
    parser.add_argument("--subtitles", help="Optional SRT subtitle file to burn into the video")
    parser.add_argument("--width", type=int, default=1080)
    parser.add_argument("--height", type=int, default=1920)
    parser.add_argument("--preset", default="veryfast", choices=["ultrafast", "superfast", "veryfast", "faster", "fast", "medium"])
    parser.add_argument("--crf", type=int, default=23)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = render_clip(args.input, args.output, args.start, args.end, subtitles=args.subtitles,
            width=args.width, height=args.height, preset=args.preset, crf=args.crf, overwrite=args.overwrite)
    except (ValueError, FileNotFoundError, FileExistsError, RenderError) as exc:
        print(f"[RENDER ERROR] {exc}", file=sys.stderr)
        return 2
    print(f"Rendered: {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
