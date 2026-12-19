from __future__ import annotations

import sys
import unittest
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from transcribe_local import resolve_effective_language

from tiktok_agent_tools.config import load_config, ConfigError
from tiktok_agent_tools.ingest import discover_videos, import_videos, IngestError
from tiktok_agent_tools.highlights import select_highlights
from tiktok_agent_tools.transcribe.whisper import Segment, segments_to_srt, transcribe_file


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

    def test_reimport_same_file_does_not_create_second_copy(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            src = root / "in" / "clip.mp4"
            src.parent.mkdir(parents=True)
            src.write_bytes(b"same-content")
            work = root / "work"

            first = import_videos(src, work_dir=work, copy_files=True)
            second = import_videos(src, work_dir=work, copy_files=True)

            self.assertEqual(len(first), 1)
            self.assertEqual(len(second), 1)
            self.assertEqual(first[0].imported_path, second[0].imported_path)
            self.assertEqual(first[0].sha256, second[0].sha256)
            self.assertEqual(second[0].duplicate_of, str(src.resolve()))
            imported = list((work / "input_imported").glob("*.mp4"))
            self.assertEqual(len(imported), 1)

    def test_two_different_files_same_name_get_distinct_copies(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            inp = root / "in"
            (inp / "a").mkdir(parents=True)
            (inp / "b").mkdir()
            (inp / "a" / "clip.mp4").write_bytes(b"content-A")
            (inp / "b" / "clip.mp4").write_bytes(b"content-B")

            items = import_videos(inp, work_dir=root / "work", copy_files=True)

            names = sorted(Path(i.imported_path).name for i in items)
            self.assertEqual(names, ["clip.mp4", "clip_1.mp4"])
            self.assertEqual(len({i.sha256 for i in items}), 2)
            self.assertNotEqual(
                Path(items[0].imported_path).read_bytes(),
                Path(items[1].imported_path).read_bytes(),
            )

    def test_identical_content_different_folders_reuses_one_copy(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            inp = root / "in"
            (inp / "a").mkdir(parents=True)
            (inp / "b").mkdir()
            (inp / "a" / "first.mp4").write_bytes(b"identical")
            (inp / "b" / "second.mp4").write_bytes(b"identical")

            items = import_videos(inp, work_dir=root / "work", copy_files=True)

            self.assertEqual(len(items), 1)
            imported = list((root / "work" / "input_imported").glob("*.mp4"))
            self.assertEqual(len(imported), 1)
            self.assertEqual(Path(items[0].imported_path).read_bytes(), b"identical")

    def test_unsupported_file(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "x.txt"
            p.write_text("x", encoding="utf-8")
            with self.assertRaises(IngestError):
                discover_videos(p)


class CliLanguageTests(unittest.TestCase):
    def test_effective_language_modes(self):
        self.assertEqual(resolve_effective_language(None, None), (None, "auto"))
        self.assertEqual(resolve_effective_language("en", None), ("en", "manual"))
        self.assertEqual(resolve_effective_language("en", "auto"), (None, "auto"))
        self.assertEqual(resolve_effective_language(None, "pl"), ("pl", "manual"))
        self.assertEqual(resolve_effective_language(None, "  auto  "), (None, "auto"))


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



class WordTimestampTests(unittest.TestCase):
    def test_transcription_requests_and_serializes_word_timestamps(self):
        with tempfile.TemporaryDirectory() as td:
            media = Path(td) / "sample.mp4"
            media.write_bytes(b"fake media")
            words = [
                SimpleNamespace(start=0.1, end=0.4, word=" Hello", probability=0.98),
                SimpleNamespace(start=0.45, end=0.8, word=" world.", probability=0.95),
            ]
            fake_segment = SimpleNamespace(start=0.1, end=0.8, text=" Hello world.", words=words)
            fake_info = SimpleNamespace(language="en", language_probability=0.99, duration=1.0)
            calls = {}
            def fake_transcribe(*args, **kwargs):
                calls.update(kwargs)
                return iter([fake_segment]), fake_info
            fake_model = SimpleNamespace(transcribe=fake_transcribe)
            fake_module = SimpleNamespace(WhisperModel=lambda *args, **kwargs: fake_model)
            with patch.dict(sys.modules, {"faster_whisper": fake_module}):
                result = transcribe_file(media)
            self.assertTrue(calls["word_timestamps"])
            self.assertEqual(len(result.segments[0].words), 2)
            self.assertEqual(result.to_dict()["segments"][0]["words"][1]["text"], "world.")
            self.assertEqual(result.to_dict()["segments"][0]["words"][0]["probability"], 0.98)

    def test_missing_word_timestamps_preserve_legacy_segment_json(self):
        segment = Segment(0.0, 1.0, "Legacy segment")
        self.assertEqual(segment.to_dict(), {"start": 0.0, "end": 1.0, "text": "Legacy segment"})

if __name__ == "__main__":
    unittest.main()
