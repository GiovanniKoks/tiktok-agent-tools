from __future__ import annotations

import unittest
from unittest.mock import patch

from tiktok_agent_tools.console import configure_console_encoding


class _Stream:
    def __init__(self):
        self.settings = None

    def reconfigure(self, **kwargs):
        self.settings = kwargs


class ConsoleEncodingTests(unittest.TestCase):
    def test_configures_stdout_and_stderr_as_utf8(self):
        stdout, stderr = _Stream(), _Stream()
        with patch("sys.stdout", stdout), patch("sys.stderr", stderr):
            configure_console_encoding()
        expected = {"encoding": "utf-8", "errors": "replace"}
        self.assertEqual(stdout.settings, expected)
        self.assertEqual(stderr.settings, expected)

    def test_stream_without_reconfigure_is_supported(self):
        class LegacyStream:
            pass

        with patch("sys.stdout", LegacyStream()), patch("sys.stderr", LegacyStream()):
            configure_console_encoding()


if __name__ == "__main__":
    unittest.main()
