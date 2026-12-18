from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from find_clips import main as clip_finder_main
from tiktok_agent_tools.clip_finder import (
    AudioSignals,
    ClipCandidate,
    ClipFinder,
    ClipScorer,
    FinderSettings,
    HeuristicScorer,
    ScoreResult,
    Silence,
    VolumePoint,
    build_utterances,
    candidates_to_json,
    load_audio_signals,
    load_transcript,
    text_similarity,
)
from tiktok_agent_tools.clip_finder.scoring import build_windows
from tiktok_agent_tools.highlights import select_highlights
from tiktok_agent_tools.transcribe.whisper import Segment

EXPECTED_FIELDS = {
    "start",
    "end",
    "duration",
    "score",
    "category",
    "hook",
    "reason",
    "transcript",
    "language",
}
FIXTURES = Path(__file__).resolve().parent / "fixtures"


class SettingsTests(unittest.TestCase):
    def test_settings_are_clamped(self):
        settings = FinderSettings(
            min_seconds=0.2,
            max_seconds=0.5,
            top_k=0,
            overlap_ratio=2.0,
            similarity_threshold=-1.0,
        )
        self.assertEqual(settings.min_seconds, 1.0)
        self.assertEqual(settings.max_seconds, 1.0)
        self.assertEqual(settings.top_k, 1)
        self.assertEqual(settings.overlap_ratio, 1.0)
        self.assertEqual(settings.similarity_threshold, 0.0)


class WindowTests(unittest.TestCase):
    def test_windows_respect_min_max_and_sentence_boundaries(self):
        segments = [
            Segment(0.0, 10.0, "First sentence is here."),
            Segment(10.2, 20.0, "Second sentence follows now."),
            Segment(20.2, 30.0, "Third sentence ends here."),
        ]
        settings = FinderSettings(min_seconds=15.0, max_seconds=25.0)
        utterances = build_utterances(segments, settings)
        windows = build_windows(utterances, settings)

        self.assertTrue(windows)
        for window in windows:
            self.assertGreaterEqual(window.duration, 15.0)
            self.assertLessEqual(window.duration, 25.0)
            self.assertTrue(window.utterances[-1].text.rstrip().endswith("."))

    def test_single_too_long_utterance_is_not_emitted(self):
        settings = FinderSettings(min_seconds=15.0, max_seconds=20.0)
        utterance = build_utterances([Segment(0.0, 30.0, "A very long line.")], settings)
        self.assertEqual(build_windows(utterance, settings), [])


class ScoringTests(unittest.TestCase):
    def test_hook_and_heuristic_signals_are_explained(self):
        window = build_windows(
            build_utterances(
                [Segment(0.0, 20.0, "Why did this happen? But wait, it worked!")],
                FinderSettings(),
            ),
            FinderSettings(),
        )[0]
        result = HeuristicScorer().score(window, "en", AudioSignals(), FinderSettings())

        self.assertIn("hook_question", result.breakdown())
        self.assertIn("punctuation_energy", result.breakdown())
        self.assertTrue(result.reason)
        self.assertIn(result.category, {"hook", "humor", "emotion", "surprise", "story", "controversy"})

    def test_audio_signals_change_score(self):
        window = build_windows(
            build_utterances(
                [Segment(0.0, 20.0, "Why did this happen? But wait, it worked.")],
                FinderSettings(),
            ),
            FinderSettings(),
        )[0]
        scorer = HeuristicScorer()
        settings = FinderSettings()

        loud = AudioSignals(volume=[VolumePoint(t, 0.95) for t in (2, 6, 10, 14, 18)])
        silent = AudioSignals(
            silences=[Silence(2.0, 18.0)],
            volume=[VolumePoint(2.0, 0.1), VolumePoint(18.0, 0.1)],
        )

        loud_result = scorer.score(window, "en", loud, settings)
        silent_result = scorer.score(window, "en", silent, settings)

        self.assertGreater(loud_result.score, silent_result.score)
        self.assertIn("volume_peak", loud_result.breakdown())
        self.assertIn("silence_penalty", silent_result.breakdown())

    def test_similarity_detects_reworded_duplicate(self):
        self.assertGreater(
            text_similarity("Why did it fail but then it worked", "Why did it fail but then it worked?"),
            0.9,
        )


class DedupeTests(unittest.TestCase):
    def test_near_duplicate_moments_are_not_repeated(self):
        repeated = "Why did it fail? But wait, the result was incredible."
        distinct_a = "Completely different topic about weather and trains today."
        distinct_b = "Another separate closing thought about music and art."
        segments = [
            Segment(0.0, 20.0, repeated),
            Segment(25.0, 45.0, distinct_a),
            Segment(50.0, 70.0, repeated),
            Segment(75.0, 95.0, distinct_b),
        ]
        settings = FinderSettings(min_seconds=15.0, max_seconds=30.0, top_k=2)

        candidates = ClipFinder(settings=settings).find(segments, language="en")

        self.assertEqual(len(candidates), 2)
        self.assertEqual(sum(1 for c in candidates if c.transcript == repeated), 1)
        self.assertLess(
            text_similarity(candidates[0].transcript, candidates[1].transcript),
            settings.similarity_threshold,
        )


class ScorerSeamTests(unittest.TestCase):
    def test_custom_scorer_can_replace_heuristic(self):
        class FixedScorer:
            def score(self, window, language, audio, settings) -> ScoreResult:
                return ScoreResult(
                    score=7.77,
                    category="custom",
                    reason="mock local model",
                    reasons=["mock local model"],
                    contributions=[],
                )

        scorer: ClipScorer = FixedScorer()
        finder = ClipFinder(settings=FinderSettings(min_seconds=15.0, max_seconds=30.0), scorer=scorer)
        candidates = finder.find([Segment(0.0, 20.0, "A complete sentence here.")], language="en")

        self.assertEqual(len(candidates), 1)
        self.assertEqual(candidates[0].score, 7.77)
        self.assertEqual(candidates[0].category, "custom")
        self.assertEqual(candidates[0].reason, "mock local model")


class JsonContractTests(unittest.TestCase):
    def test_candidate_rows_have_exact_contract_fields(self):
        segments, language, source = load_transcript(FIXTURES / "clip_finder_transcript.json")
        audio = load_audio_signals(FIXTURES / "clip_finder_audio_signals.json")
        candidates = ClipFinder(settings=FinderSettings(min_seconds=15.0, max_seconds=45.0)).find(
            segments, language=language, audio_signals=audio
        )
        payload = candidates_to_json(
            candidates,
            language=language,
            settings=FinderSettings(min_seconds=15.0, max_seconds=45.0),
            source_file=source,
            audio_signals_used=audio.available,
        )
        rows = json.loads(json.dumps(payload, ensure_ascii=False))["candidates"]

        self.assertTrue(rows)
        self.assertEqual(language, "en")
        for row in rows:
            self.assertEqual(set(row), EXPECTED_FIELDS)
            self.assertTrue(row["hook"])
            self.assertTrue(row["reason"])
            self.assertTrue(row["transcript"])
            self.assertEqual(row["language"], "en")

    def test_stage1_api_is_still_importable(self):
        self.assertTrue(callable(select_highlights))


class EndToEndTests(unittest.TestCase):
    def test_cli_end_to_end_with_mock_transcript_and_audio(self):
        with tempfile.TemporaryDirectory() as td:
            output = Path(td) / "nested" / "candidates.json"
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = clip_finder_main(
                    [
                        "--transcript", str(FIXTURES / "clip_finder_transcript.json"),
                        "--audio-signals", str(FIXTURES / "clip_finder_audio_signals.json"),
                        "--output", str(output),
                        "--min-seconds", "15",
                        "--max-seconds", "45",
                        "--top-k", "3",
                    ]
                )

            self.assertEqual(code, 0)
            self.assertTrue(output.exists())
            payload = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(payload["language"], "en")
            self.assertTrue(payload["audio_signals_used"])
            self.assertGreaterEqual(payload["count"], 1)
            for row in payload["candidates"]:
                self.assertEqual(set(row), EXPECTED_FIELDS)
                self.assertGreaterEqual(row["duration"], 15.0)
                self.assertLessEqual(row["duration"], 45.0)
                self.assertGreaterEqual(row["score"], 0.0)
                self.assertLessEqual(row["score"], 10.0)

    def test_cli_language_override_is_not_forced_to_polish(self):
        with tempfile.TemporaryDirectory() as td:
            output = Path(td) / "candidates.json"
            with redirect_stdout(io.StringIO()):
                code = clip_finder_main(
                    [
                        "--transcript", str(FIXTURES / "clip_finder_transcript.json"),
                        "--output", str(output),
                        "--language", "es",
                    ]
                )
            payload = json.loads(output.read_text(encoding="utf-8"))

            self.assertEqual(code, 0)
            self.assertEqual(payload["language"], "es")
            self.assertTrue(all(row["language"] == "es" for row in payload["candidates"]))

    def test_cli_can_read_config_values(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            config = root / "config.yaml"
            config.write_text(
                "language:\n  mode: auto\n"
                "transcription:\n  model: tiny\n  device: cpu\n  compute_type: int8\n"
                "highlights:\n  target_clips_per_day: 2\n  min_seconds: 20\n  max_seconds: 35\n",
                encoding="utf-8",
            )
            output = root / "candidates.json"
            with redirect_stdout(io.StringIO()):
                code = clip_finder_main(
                    [
                        "--transcript", str(FIXTURES / "clip_finder_transcript.json"),
                        "--config", str(config),
                        "--output", str(output),
                    ]
                )
            payload = json.loads(output.read_text(encoding="utf-8"))

            self.assertEqual(code, 0)
            self.assertLessEqual(payload["count"], 2)
            self.assertEqual(payload["settings"]["min_seconds"], 20.0)
            self.assertEqual(payload["settings"]["max_seconds"], 35.0)
            for row in payload["candidates"]:
                self.assertGreaterEqual(row["duration"], 20.0)
                self.assertLessEqual(row["duration"], 35.0)


if __name__ == "__main__":
    unittest.main()
