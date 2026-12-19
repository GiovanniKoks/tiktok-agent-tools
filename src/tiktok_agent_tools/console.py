from __future__ import annotations

import sys
from typing import TextIO


def configure_console_encoding() -> None:
    """Use UTF-8 for CLI output on Windows consoles with legacy code pages."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                # Embedded consoles and closed streams may not support reconfiguration.
                pass
