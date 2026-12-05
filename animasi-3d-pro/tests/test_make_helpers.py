import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from make import blender_sfx, slugify  # noqa: E402


class MakeHelpersTests(unittest.TestCase):
    def test_slugify_transliterates_title(self):
        self.assertEqual(slugify("Kue & Bintang!"), "kue-bintang")

    def test_blender_sfx_adds_animation_and_explicit_cues(self):
        events = [
            {"t": 1.0, "who": "bobi", "v": "jump", "a": ["1.2"]},
            {"t": 2.0, "who": "fx", "v": "fx", "a": ["confetti", "bobi"]},
            {"t": 3.0, "who": "sfx", "v": "sfx", "a": ["ding", "0.5"]},
            {"t": 4.0, "who": "kue", "v": "arc", "a": ["1", "1", "2", "0.8", "0"]},
        ]
        cues = blender_sfx(events, 10)
        self.assertEqual(cues, sorted(cues, key=lambda cue: cue["t"]))
        self.assertIn("jump", [cue["k"] for cue in cues])
        self.assertIn("land", [cue["k"] for cue in cues])
        self.assertIn("confetti", [cue["k"] for cue in cues])
        self.assertIn("ding", [cue["k"] for cue in cues])
        self.assertIn("whoosh", [cue["k"] for cue in cues])

    def test_blender_sfx_drops_cues_after_clip(self):
        cues = blender_sfx([{"t": 20, "who": "bobi", "v": "pop", "a": []}], 10)
        self.assertEqual(cues, [])


if __name__ == "__main__":
    unittest.main()
