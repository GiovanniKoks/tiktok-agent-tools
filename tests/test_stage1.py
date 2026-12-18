from __future__ import annotations

import unittest
import tempfile
from pathlib import Path

from tiktok_agent_tools.config import load_config, ConfigError
from tiktok_agent_tools.ingest import discover_videos, import_videos, IngestError
from tiktok_agent_tools.highlights import select_highlights
from tiktok_agent_tools.transcribe.whisper import Segment, segments_to_srt


class ConfigTests(unittest.TestCase):
    def test_load_config_and_auto_language(self):
        with tempfile.TemporaryDirectory() as td:
            cfgp = Path(td) / "config.yaml"
            cfgp.write_text("language:\n  mode: auto\ntranscription:\n  model: tiny\n  device: cpu\n  compute_type: int8\n", encoding="utf-8")
            cfg = load_config(cfgp)
            self.assertIsNone(cfg.resolved_language())
            self.assertEqual(cfg.transcription["model"], "tiny")

    def test_manual_language_requires_code(self):
        with tempfile.TemporaryDirectory() as td:
            cfgp = Path(td) / "config.yaml"
            cfgp.write_text("language:\n  mode: manual\n", encoding="utf-8")
            with self.assertRaises(ConfigError):
                load_config(cfgp)

    def test_manual_language_ok(self):
        with tempfile.TemporaryDirectory() as td:
            cfgp = Path(td) / "config.yaml"
            cfgp.write_text("language:\n  mode: manual\n  manual_code: en\n", encoding="utf-8")
            cfg = load_config(cfgp)
            self.assertEqual(cfg.resolved_language(), "en")


class IngestTests(unittest.TestCase):
    def test_import_mp4_mov_mkv_and_ignore_other(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            inp = root / "in"
            inp.mkdir()
            for name in ["a.mp4", "b.mov", "c.mkv", "skip.txt"]:
                (inp / name).write_bytes(b"x")
            items = import_videos(inp, work_dir=root / "work", copy_files=True)
            self.assertEqual([i.extension for i in items], [".mp4", ".mov", ".mkv"])
            self.assertTrue(all(Path(i.imported_path).exists() for i in items))

    def test_unsupported_file(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.txt"
            p.write_text("x", encoding="utf-8")
            with self.assertRaises(IngestError):
                discover_videos(p)


class SrtTests(unittest.TestCase):
    def test_srt_format(self):
        srt = segments_to_srt([Segment(0, 1.25, "Hello"), Segment(61.5, 62.0, "world")])
        self.assertIn("00:00:00,000 --> 00:00:01,250", srt)
        self.assertIn("00:01:01,500 --> 00:01:02,000", srt)


class HighlightTests(unittest.TestCase):
    def test_highlights_respect_min_max(self):
        segs = [Segment(i * 10.0, (i + 1) * 10.0, f"Word word word number {i} how why secret") for i in range(8)]
        hs = select_highlights(segs, min_seconds=20, max_seconds=45, top_k=3, keywords=["secret"])
        self.assertLessEqual(len(hs), 3)
        for h in hs:
            self.assertGreaterEqual(h.duration, 20.0)
            self.assertLessEqual(h.duration, 45.0 + 10.0)


if __name__ == "__main__":
    unittest.main()
