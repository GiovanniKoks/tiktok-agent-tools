import unittest

from tiktok_agent_tools.clip_finder.scene_intelligence import SceneEvidence, fuse_scene_evidence


class SceneEvidenceTests(unittest.TestCase):
    def test_visual_only_gift_opening_is_a_valid_candidate(self):
        results = fuse_scene_evidence([
            SceneEvidence(10, 18, "gift_opening", .94, "local_vision",
                          "hands open a wrapped present", "visual", (.2, .3, .5, .5))
        ], min_seconds=5)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].category, "surprise")
        self.assertGreater(results[0].score, 9.0)
        self.assertIn("gift_opening", results[0].reasons[0])

    def test_evidence_from_multiple_local_modalities_fuses(self):
        results = fuse_scene_evidence([
            SceneEvidence(20, 26, "reaction", .8, "local_vision", "streamer reacts", "visual"),
            SceneEvidence(21, 25, "laughter", .9, "local_audio", "laughter detected", "audio"),
            SceneEvidence(20, 27, "punchline", .7, "whisper_local", "short payoff", "transcript"),
        ], min_seconds=3)

        self.assertEqual(len(results), 1)
        self.assertEqual(len(results[0].evidence), 3)
        self.assertGreater(results[0].score, 7.0)

    def test_visual_only_score_is_not_penalized_for_missing_audio_or_transcript(self):
        visual = fuse_scene_evidence([
            SceneEvidence(1, 8, "object_reveal", .8, "local_vision", category="visual")
        ], min_seconds=3)[0]
        self.assertAlmostEqual(visual.score, 8.0)

    def test_duplicate_overlapping_events_are_not_returned_twice(self):
        results = fuse_scene_evidence([
            SceneEvidence(0, 10, "gift_opening", .9, "vision", category="visual"),
            SceneEvidence(1, 9, "object_reveal", .8, "vision", category="visual"),
        ], min_seconds=3)
        self.assertEqual(len(results), 1)

    def test_invalid_confidence_and_regions_are_rejected(self):
        with self.assertRaises(ValueError):
            SceneEvidence(0, 2, "reaction", 1.2, "vision")
        with self.assertRaises(ValueError):
            SceneEvidence(0, 2, "reaction", .8, "vision", region=(.8, .8, .4, .4))


if __name__ == "__main__":
    unittest.main()
