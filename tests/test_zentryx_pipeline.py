from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from scripts import run_zentryx
from tiktok_agent_tools.clip_finder.models import ClipCandidate
from tiktok_agent_tools.transcribe.whisper import Segment, TranscriptionResult


class ZentryxPipelineTests(unittest.TestCase):
    def _candidate(self):
        return ClipCandidate(
            start=0.0, end=2.0, duration=2.0, score=4.2, category="story",
            hook="The server crashed and we fixed it.", reason="A complete explanation.",
            transcript="The server crashed and we fixed it.", language="en",
        )

    def test_pipeline_transcribes_finds_candidates_and_writes_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "input.mp4"
            source.write_bytes(b"test video")
            output = root / "output"
            work = root / "work"
            config = root / "config.yaml"
            config.write_text(
                f'paths:\n  input_dir: "{root.as_posix()}"\n'
                f'  work_dir: "{work.as_posix()}"\n'
                f'  output_dir: "{output.as_posix()}"\n'
                'highlights:\n  min_seconds: 1\n  max_seconds: 30\n  target_clips_per_day: 2\n',
                encoding="utf-8",
            )
            transcription = TranscriptionResult(
                source_file=str(source), language="en", language_probability=0.99,
                duration=20.0, segments=[Segment(0.0, 20.0, "The server crashed and we fixed it.")],
                text="The server crashed and we fixed it.",
            )
            candidate = self._candidate()
            with patch("scripts.run_zentryx.transcribe_file", return_value=transcription), patch(
                "scripts.run_zentryx.ClipFinder.find", return_value=[candidate]
            ), patch("scripts.run_zentryx._render_candidate", return_value={
                "video": str(output / "clip.mp4"), "qa_passed": True, "qa_issues": [],
            }) as render:
                code = run_zentryx.main(["--config", str(config), "--input", str(source)])

            manifest = json.loads((output / "zentryx_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(code, 0)
            self.assertEqual(len(manifest["videos"]), 1)
            self.assertEqual(manifest["videos"][0]["candidate_count"], 1)
            self.assertTrue(manifest["videos"][0]["transcript_json"])
            self.assertTrue(manifest["videos"][0]["candidates_json"])
            self.assertTrue(manifest["videos"][0]["clips"][0]["qa_passed"])
            render.assert_called_once()

    def test_pipeline_reports_missing_reused_transcript_without_crashing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "input.mp4"
            source.write_bytes(b"test video")
            output, work = root / "output", root / "work"
            config = root / "config.yaml"
            config.write_text(
                f'paths:\n  input_dir: "{root.as_posix()}"\n'
                f'  work_dir: "{work.as_posix()}"\n'
                f'  output_dir: "{output.as_posix()}"\n',
                encoding="utf-8",
            )
            code = run_zentryx.main(["--config", str(config), "--input", str(source), "--skip-transcription"])
            manifest = json.loads((output / "zentryx_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(code, 1)
            self.assertEqual(len(manifest["errors"]), 1)
            self.assertIn("Run without --skip-transcription first", manifest["errors"][0]["error"])

    def test_render_prefers_word_synced_ass_and_runs_qa(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.mp4"
            source.write_bytes(b"source")
            transcript_json = root / "transcript.json"
            transcript_json.write_text(json.dumps({
                "segments": [{
                    "start": 0.0, "end": 2.0, "text": "Hello world.",
                    "words": [
                        {"start": 0.1, "end": 0.7, "text": "Hello"},
                        {"start": 0.8, "end": 1.5, "text": "world."},
                    ],
                }]
            }), encoding="utf-8")
            transcript_srt = root / "transcript.srt"
            transcript_srt.write_text("1\n00:00:00,100 --> 00:00:01,500\nHello world.\n", encoding="utf-8")
            candidate = self._candidate()
            target = root / "clip.mp4"
            args = SimpleNamespace(
                width=1080, height=1920, preset="medium", crf=18, overwrite=False,
            )
            qa = SimpleNamespace(
                passed=True, issues=(), duration=2.0, width=1080, height=1920,
                video_codec="h264", audio_codec="aac",
            )
            def fake_render(*args, **kwargs):
                ass_path = Path(kwargs["subtitles"])
                self.assertTrue(ass_path.is_file())
                self.assertIn("Dialogue:", ass_path.read_text(encoding="utf-8"))
                return target
            with patch("scripts.run_zentryx.render_clip", side_effect=fake_render), patch(
                "scripts.run_zentryx.inspect_clip", return_value=qa
            ):
                result = run_zentryx._render_candidate(source, transcript_json, transcript_srt, candidate, target, args)
            self.assertTrue(result["qa_passed"])
            self.assertTrue(target.with_suffix(".ass").is_file())
            self.assertIn("Dialogue:", target.with_suffix(".ass").read_text(encoding="utf-8"))

    def test_render_falls_back_to_srt_when_selected_range_has_no_word_times(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "source.mp4"
            source.write_bytes(b"source")
            transcript_json = root / "transcript.json"
            transcript_json.write_text(json.dumps({
                "segments": [{"start": 10.5, "end": 12.5, "text": "Hello world."}]
            }), encoding="utf-8")
            transcript_srt = root / "transcript.srt"
            transcript_srt.write_text("1\n00:00:10,500 --> 00:00:12,500\nHello world.\n", encoding="utf-8")
            candidate = ClipCandidate(
                start=10.0, end=12.0, duration=2.0, score=4.2, category="story",
                hook="Hello world.", reason="A complete thought.", transcript="Hello world.", language="en",
            )
            target = root / "clip.mp4"
            args = SimpleNamespace(width=1080, height=1920, preset="medium", crf=18, overwrite=False)
            qa = SimpleNamespace(passed=True, issues=(), duration=2.0, width=1080, height=1920,
                                 video_codec="h264", audio_codec="aac")

            def fake_render(*args, **kwargs):
                subtitle = Path(kwargs["subtitles"])
                self.assertTrue(subtitle.is_file())
                self.assertIn("00:00:00,500 --> 00:00:02,000", subtitle.read_text(encoding="utf-8"))
                return target

            with patch("scripts.run_zentryx.render_clip", side_effect=fake_render) as render, patch(
                "scripts.run_zentryx.inspect_clip", return_value=qa
            ):
                result = run_zentryx._render_candidate(source, transcript_json, transcript_srt, candidate, target, args)
            self.assertTrue(result["qa_passed"])
            self.assertTrue(target.with_suffix(".srt").is_file())
            self.assertIn("00:00:00,500 --> 00:00:02,000", target.with_suffix(".srt").read_text(encoding="utf-8"))
            self.assertFalse(target.with_suffix(".ass").exists())


if __name__ == "__main__":
    unittest.main()
