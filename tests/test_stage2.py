from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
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
from tiktok_agent_tools.clip_finder.models import CandidateWindow, Utterance
from tiktok_agent_tools.clip_finder.io import ClipFinderInputError
from tiktok_agent_tools.clip_finder.scoring import _resolution_in_window, build_windows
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
    "reasons",
    "score_breakdown",
    "audio_signals_used",
    "timestamps_approximate",
    "title",
    "summary",
    "metadata_confidence",
}
FIXTURES = Path(__file__).resolve().parent / "fixtures"


class SettingsTests(unittest.TestCase):
    def test_non_finite_settings_are_rejected(self):
        for name in ("min_seconds", "max_seconds", "hook_seconds", "max_gap_seconds", "overlap_ratio", "similarity_threshold"):
            for value in (float("nan"), float("inf"), float("-inf")):
                with self.subTest(name=name, value=value):
                    with self.assertRaises(ValueError):
                        FinderSettings(**{name: value})

    def test_non_finite_top_k_is_rejected(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    FinderSettings(top_k=value)

    def test_fractional_top_k_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "top_k"):
            FinderSettings(top_k=1.5)

    def test_cli_reports_invalid_numeric_settings_without_traceback(self):
        stderr = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(stderr):
            code = clip_finder_main(["--transcript", str(FIXTURES / "clip_finder_transcript.json"), "--min-seconds", "nan"])
        self.assertEqual(code, 2)
        self.assertIn("[CLIP FINDER ERROR]", stderr.getvalue())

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

    def test_overlapping_silence_intervals_are_not_double_counted(self):
        window = CandidateWindow(
            start=0.0, end=20.0, text="A complete example with enough words to test silence coverage.",
            hook="A complete example", utterances=[Utterance(0.0, 20.0, "A complete example with enough words to test silence coverage.")],
        )
        scorer = HeuristicScorer()
        settings = FinderSettings()
        once = scorer.score(window, "en", AudioSignals(silences=[Silence(2.0, 12.0)]), settings)
        overlapping = scorer.score(
            window, "en",
            AudioSignals(silences=[Silence(2.0, 12.0), Silence(2.0, 12.0)]),
            settings,
        )
        self.assertEqual(
            once.breakdown()["silence_penalty"],
            overlapping.breakdown()["silence_penalty"],
        )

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

        class EqualScoreScorer:
            def score(self, window, language, audio, settings):
                return ScoreResult(5.0, "story", "test scorer", [], [])

        # Isolate deduplication from ranking: every candidate receives the
        # same score, so this test checks only temporal/text similarity.
        candidates = ClipFinder(settings=settings, scorer=EqualScoreScorer()).find(
            segments, language="en"
        )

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
            self.assertIsInstance(row["reasons"], list)
            self.assertIsInstance(row["score_breakdown"], dict)
            self.assertIsInstance(row["audio_signals_used"], bool)
            self.assertIsInstance(row["timestamps_approximate"], bool)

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
                self.assertIsInstance(row["score_breakdown"], dict)
                self.assertIsInstance(row["reasons"], list)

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


class AuditRegressionTests(unittest.TestCase):
    def _window(
        self,
        text: str,
        duration: float = 20.0,
        prev_text: str | None = None,
        next_text: str | None = None,
        utterances: list[Utterance] | None = None,
    ) -> CandidateWindow:
        return CandidateWindow(
            start=0.0,
            end=duration,
            text=text,
            hook=text[:180],
            utterances=utterances or [Utterance(0.0, duration, text, [0])],
            prev_text=prev_text,
            next_text=next_text,
        )

    def _score(
        self,
        text: str,
        duration: float = 20.0,
        audio: AudioSignals | None = None,
        prev_text: str | None = None,
        next_text: str | None = None,
        utterances: list[Utterance] | None = None,
    ):
        window = self._window(text, duration, prev_text, next_text, utterances)
        return HeuristicScorer().score(window, "en", audio or AudioSignals(), FinderSettings())

    def test_hype_words_without_evidence_do_not_beat_concrete_reversal(self):
        hype = self._score("Amazing. Shocking. Wait. This is wild.")
        concrete = self._score(
            "We were down zero three. I swapped rifles. Next round I got four kills in twelve seconds."
        )

        self.assertGreater(concrete.score, hype.score)
        self.assertIn("hype_without_evidence_penalty", hype.breakdown())
        self.assertIn("wait_without_turn_penalty", hype.breakdown())
        self.assertNotIn("category_emotion", hype.breakdown())

    def test_question_without_answer_scores_lower_than_answered_question(self):
        no_answer = self._score("Why did it fail? Who knows.")
        with_answer = self._score("Why did it fail? Because we skipped one step. Then it worked.")

        self.assertGreater(with_answer.score, no_answer.score)
        self.assertIn("answer_in_clip", with_answer.breakdown())
        self.assertNotIn("answer_in_clip", no_answer.breakdown())

    def test_short_fragment_is_not_automatically_a_hook(self):
        result = self._score("He restarted the game. It worked.")

        self.assertNotEqual(result.category, "hook")
        self.assertNotIn("category_hook", result.breakdown())
        self.assertIn("category_story", result.breakdown())

    def test_context_dependency_and_continuation_are_penalized(self):
        continuation = self._score(
            "it broke again",
            prev_text="I was thinking about a bug",
            next_text="because the patch was old",
        )
        clean = self._score(
            "The server crashed again.",
            prev_text="Here is the bug.",
            next_text="Now the fix.",
        )

        self.assertIn("start_penalty", continuation.breakdown())
        self.assertIn("context_dependency_penalty", continuation.breakdown())
        self.assertGreater(clean.score, continuation.score)

    def test_audio_reaction_counts_only_near_the_punchline(self):
        window = self._window("That was impossible. Then it worked.", duration=20.0)
        tail = AudioSignals(volume=[VolumePoint(1.0, 0.2), VolumePoint(19.0, 0.95)])
        start = AudioSignals(volume=[VolumePoint(1.0, 0.95), VolumePoint(19.0, 0.2)])
        scorer = HeuristicScorer()

        tail_result = scorer.score(window, "en", tail, FinderSettings())
        start_result = scorer.score(window, "en", start, FinderSettings())

        self.assertIn("audio_reaction", tail_result.breakdown())
        self.assertNotIn("audio_reaction", start_result.breakdown())
        self.assertGreater(tail_result.score, start_result.score)

    def test_laughter_and_humor_words_are_labeled_as_heuristic(self):
        result = self._score("That was actually funny, chat. Haha.")

        self.assertEqual(result.category, "humor")
        self.assertIn("humor_signal", result.breakdown())
        self.assertIn("humor", result.reason)

    def test_internal_sentences_become_separate_utterances(self):
        settings = FinderSettings(min_seconds=8.0, max_seconds=20.0)
        segments = [Segment(0.0, 20.0, "First idea is complete. Second idea starts here.")]

        utterances = build_utterances(segments, settings)
        windows = build_windows(utterances, settings)

        self.assertGreaterEqual(len(utterances), 2)
        self.assertTrue(
            any(window.text.startswith("First idea") and window.text.endswith("here.") for window in windows)
        )

    def test_gaming_stream_clip_has_answer_or_resolution(self):
        segments = [
            Segment(0.0, 4.0, "Okay chat, one more try."),
            Segment(4.2, 8.0, "If I win this round, I quit the game forever."),
            Segment(8.2, 14.0, "We were down zero and three."),
            Segment(14.2, 20.0, "I swapped to the old rifle."),
            Segment(20.2, 26.0, "Next round I got four kills in twelve seconds."),
            Segment(26.2, 30.0, "No way, that actually worked."),
            Segment(30.2, 33.0, "Let's go!"),
        ]
        settings = FinderSettings(min_seconds=15.0, max_seconds=35.0, top_k=1)

        candidates = ClipFinder(settings=settings).find(segments, language="en")

        self.assertTrue(candidates)
        best = candidates[0]
        self.assertIn(best.category, {"hook", "humor", "surprise", "story"})
        self.assertTrue(
            any(key in best.score_breakdown for key in ("answer_in_clip", "resolution", "punchline"))
        )
        self.assertIn("clean_boundaries", best.score_breakdown)

    def test_common_polish_w_is_not_counted_as_story_sequence(self):
        utterances = [
            Utterance(0.0, 6.0, "W domu jest ciepło.", [0]),
            Utterance(6.0, 12.0, "W sklepie jest tłok.", [1]),
            Utterance(12.0, 20.0, "W mieście pada deszcz.", [2]),
        ]
        result = self._score(
            "W domu jest ciepło. W sklepie jest tłok. W mieście pada deszcz.",
            utterances=utterances,
        )

        self.assertLess(result.breakdown().get("category_story", 0.0), 1.0)

    def test_stream_near_duplicate_clutches_are_not_repeated(self):
        clutch = "I got four kills in twelve seconds. No way, that actually worked."
        distinct = "Then the server crashed and the whole chat went silent for a moment."
        segments = [
            Segment(0.0, 20.0, clutch),
            Segment(25.0, 45.0, distinct),
            Segment(50.0, 70.0, clutch),
        ]
        settings = FinderSettings(min_seconds=15.0, max_seconds=25.0, top_k=2)

        candidates = ClipFinder(settings=settings).find(segments, language="en")

        self.assertEqual(len(candidates), 2)
        self.assertEqual(sum(1 for candidate in candidates if "four kills" in candidate.transcript), 1)



class SecondAuditRegressionTests(unittest.TestCase):
    def _window(self, text, prev=None):
        return CandidateWindow(0.0, 20.0, text, text[:180], [Utterance(0.0, 20.0, text, [0])], prev_text=prev)

    def test_sentence_split_timestamps_are_marked_approximate(self):
        items = build_utterances(
            [Segment(0.0, 12.0, "Short. This is a much longer sentence with many more words.")],
            FinderSettings(min_seconds=1.0, max_seconds=60.0),
        )
        self.assertEqual(len(items), 2)
        self.assertTrue(all(item.timestamps_approximate for item in items))

    def test_context_openers_in_english_and_polish_are_penalized(self):
        for text in ("It broke again.", "Because the patch was old.", "So we stopped.", "To znowu nie działa.", "Bo aktualizacja była stara.", "Więc przestaliśmy."):
            result = HeuristicScorer().score(self._window(text, "The previous thought is unfinished"), "en", AudioSignals(), FinderSettings())
            self.assertIn("context_dependency_penalty", result.breakdown(), text)

    def test_trailing_connector_is_not_a_clean_ending(self):
        result = HeuristicScorer().score(self._window("The team tried three different fixes because"), "en", AudioSignals(), FinderSettings())
        self.assertIn("boundary_penalty", result.breakdown())

    def test_clear_question_with_payoff_beats_rhetorical_question(self):
        scorer = HeuristicScorer()
        weak = scorer.score(self._window("Why do people always make the same mistake? Nobody knows."), "en", AudioSignals(), FinderSettings())
        strong = scorer.score(self._window("Why did our game server crash? The logs showed a memory leak, and we fixed it by restarting the service."), "en", AudioSignals(), FinderSettings())
        self.assertNotIn("hook_signal", weak.breakdown())
        self.assertIn("hook_signal", strong.breakdown())
        self.assertGreater(strong.score, weak.score)

    def test_bare_outcome_words_are_not_a_resolution(self):
        self.assertFalse(_resolution_in_window(self._window("I worked. We won. Finally.")))
        self.assertTrue(_resolution_in_window(self._window("The match looked lost. We changed strategy, and that is why we won in the final round.")))

    def test_neutral_conflict_word_does_not_force_controversy(self):
        result = HeuristicScorer().score(self._window("The server is always running. The result is displayed on the screen."), "en", AudioSignals(), FinderSettings())
        self.assertNotEqual(result.category, "controversy")
        self.assertNotIn("controversy_signal", result.breakdown())


class StrictInputValidationTests(unittest.TestCase):
    def _write_json(self, root, name, payload):
        path = Path(root) / name
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_audio_signals_reject_non_list_collections(self):
        with tempfile.TemporaryDirectory() as td:
            path = self._write_json(td, "audio.json", {"silences": {"start": 1, "end": 2}})
            with self.assertRaisesRegex(ClipFinderInputError, "silences.*list"):
                load_audio_signals(path)

    def test_audio_signals_reject_malformed_entries_instead_of_ignoring(self):
        cases = [
            {"silences": [{"start": 1}]},
            {"silences": ["bad"]},
            {"silences": [{"start": 3, "end": 2}]},
            {"silences": [{"start": -1, "end": 2}]},
            {"volume": [{"time": 1}]},
            {"volume": [{"time": -1, "level": 0.5}]},
        ]
        with tempfile.TemporaryDirectory() as td:
            for index, payload in enumerate(cases):
                with self.subTest(payload=payload):
                    path = self._write_json(td, f"audio-{index}.json", payload)
                    with self.assertRaises(ClipFinderInputError):
                        load_audio_signals(path)

    def test_audio_signals_accept_valid_and_empty_optional_fields(self):
        with tempfile.TemporaryDirectory() as td:
            path = self._write_json(td, "audio.json", {
                "silences": [{"start": 1, "end": 2}],
                "volume": [{"time": 1.5, "level": 0.8}],
            })
            signals = load_audio_signals(path)
            self.assertEqual(len(signals.silences), 1)
            self.assertEqual(len(signals.volume), 1)
            empty = self._write_json(td, "empty.json", {"silences": None, "volume": None})
            self.assertFalse(load_audio_signals(empty).available)

    def test_word_timestamps_are_loaded_and_used_for_exact_sentence_boundaries(self):
        payload = {"language": "en", "segments": [{
            "start": 0.0, "end": 5.0, "text": "Short. A much longer sentence follows.",
            "words": [
                {"start": 0.1, "end": 0.8, "text": "Short."},
                {"start": 1.0, "end": 1.4, "text": "A"},
                {"start": 1.4, "end": 1.9, "text": "much"},
                {"start": 1.9, "end": 2.5, "text": "longer"},
                {"start": 2.5, "end": 3.1, "text": "sentence"},
                {"start": 3.1, "end": 4.0, "text": "follows."},
            ],
        }]}
        with tempfile.TemporaryDirectory() as td:
            path = self._write_json(td, "words.json", payload)
            segments, language, _ = load_transcript(path)
        self.assertEqual(language, "en")
        self.assertEqual(len(segments[0].words), 6)
        utterances = build_utterances(segments, FinderSettings(min_seconds=1.0, max_seconds=60.0))
        self.assertEqual(len(utterances), 2)
        self.assertAlmostEqual(utterances[0].start, 0.1)
        self.assertAlmostEqual(utterances[0].end, 0.8)
        self.assertAlmostEqual(utterances[1].start, 1.0)
        self.assertAlmostEqual(utterances[1].end, 4.0)
        self.assertFalse(any(item.timestamps_approximate for item in utterances))

    def test_invalid_word_timestamps_are_rejected(self):
        cases = [
            [{"start": 0.8, "end": 0.4, "text": "bad"}],
            [{"start": -0.1, "end": 0.4, "text": "bad"}],
            [{"start": 0.1, "end": 1.2, "text": "outside"}],
            [{"start": 0.1, "end": 0.4, "text": "one"}, {"start": 0.2, "end": 0.5, "text": "two"}],
        ]
        with tempfile.TemporaryDirectory() as td:
            for index, words in enumerate(cases):
                path = self._write_json(td, f"bad-words-{index}.json", {
                    "segments": [{"start": 0.0, "end": 1.0, "text": "bad words", "words": words}]
                })
                with self.subTest(words=words), self.assertRaises(ClipFinderInputError):
                    load_transcript(path)

    def test_transcript_rejects_negative_timestamps(self):
        with tempfile.TemporaryDirectory() as td:
            path = self._write_json(td, "transcript.json", {
                "segments": [{"start": -0.1, "end": 1, "text": "invalid"}]
            })
            with self.assertRaisesRegex(ClipFinderInputError, "non-negative"):
                load_transcript(path)


if __name__ == "__main__":
    unittest.main()
