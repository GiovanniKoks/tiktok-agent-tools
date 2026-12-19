from __future__ import annotations

import argparse
import sys

from tiktok_agent_tools.console import configure_console_encoding
from tiktok_agent_tools.qa import QAUnavailable, inspect_clip


def main(argv: list[str] | None = None) -> int:
    configure_console_encoding()
    parser = argparse.ArgumentParser(description="Check rendered MP4 metadata with local ffprobe.")
    parser.add_argument("--input", required=True, help="Rendered video path")
    parser.add_argument("--width", type=int, default=1080)
    parser.add_argument("--height", type=int, default=1920)
    parser.add_argument("--expected-duration", type=float)
    parser.add_argument("--duration-tolerance", type=float, default=0.75)
    parser.add_argument("--require-audio", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = inspect_clip(args.input, expected_width=args.width, expected_height=args.height,
            expected_duration=args.expected_duration, duration_tolerance=args.duration_tolerance,
            require_audio=args.require_audio)
    except (ValueError, FileNotFoundError, QAUnavailable) as exc:
        print(f"[QA ERROR] {exc}", file=sys.stderr)
        return 2
    print(f"File: {report.path}")
    print(f"Video: {report.video_codec or 'missing'} {report.width or '?'}x{report.height or '?'}")
    print(f"Audio: {report.audio_codec or 'none'}")
    print(f"Duration: {report.duration if report.duration is not None else 'unknown'}")
    for issue in report.issues:
        print(f"[FAIL:{issue.code}] {issue.message}")
    if report.passed:
        print("[PASS] Technical metadata checks passed.")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
