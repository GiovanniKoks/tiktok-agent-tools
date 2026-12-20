import json
import tempfile
import unittest
from pathlib import Path

from tiktok_agent_tools.clip_finder.finder import ClipFinder
from tiktok_agent_tools.clip_finder.io import load_scene_evidence
from tiktok_agent_tools.clip_finder.models import FinderSettings
from tiktok_agent_tools.transcribe.whisper import Segment


class SceneEvidencePipelineTests(unittest.TestCase):
    def test_visual_event_can_be_selected_without_any_transcript(self):
        finder = ClipFinder(FinderSettings(min_seconds=3, max_seconds=20, top_k=3))
        clips = finder.find([], scene_evidence=[
            __import__("tiktok_agent_tools.clip_finder.scene_intelligence", fromlist=["SceneEvidence"]).SceneEvidence(
                12, 21, "gift_opening", .96, "local_vision",
                "A person opens a wrapped gift and reveals an object", "visual",
                (.15, .2, .7, .7),
            )
        ])
        self.assertEqual(len(clips), 1)
        self.assertEqual(clips[0].category, "surprise")
        self.assertEqual(clips[0].start, 12)
        self.assertEqual(clips[0].transcript, "")
        self.assertEqual(clips[0].metadata_confidence, "model_evidence")

    def test_visual_candidate_competes_with_transcript_candidate(self):
        finder = ClipFinder(FinderSettings(min_seconds=3, max_seconds=30, top_k=5))
        clips = finder.find(
            [Segment(1, 8, "I have been trying this challenge for three days and finally won.")],
            scene_evidence=[
                __import__("tiktok_agent_tools.clip_finder.scene_intelligence", fromlist=["SceneEvidence"]).SceneEvidence(
                    30, 40, "gameplay_clutch", .99, "local_vision",
                    "Last-second win in gameplay", "visual",
                )
            ],
        )
        self.assertTrue(any(c.category == "surprise" and c.start == 30 for c in clips))

    def test_load_scene_evidence_json(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "events.json"
            path.write_text(json.dumps({"evidence": [{
                "start": 2, "end": 7, "kind": "object_reveal",
                "confidence": .9, "source": "local_vision", "category": "visual",
                "region": [.1, .2, .3, .4],
            }]}), encoding="utf-8")
            items = load_scene_evidence(path)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].kind, "object_reveal")
        self.assertEqual(items[0].region, (.1, .2, .3, .4))

    def test_bad_scene_evidence_json_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "events.json"
            path.write_text('{"evidence":[{"start":0,"end":2,"kind":"reaction","confidence":2,"source":"vision"}]}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_scene_evidence(path)


if __name__ == "__main__":
    unittest.main()
