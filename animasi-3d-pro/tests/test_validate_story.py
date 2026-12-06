import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from validate_story import load_story, validate_story  # noqa: E402


class ValidateStoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.example = load_story(ROOT / "examples" / "bobi-kue.json")

    def test_example_is_valid(self):
        self.assertEqual(validate_story(self.example), [])

    def test_unknown_actor_is_reported(self):
        story = copy.deepcopy(self.example)
        story["shots"][0]["do"].append("ghost jump")
        errors = validate_story(story)
        self.assertTrue(any("subjek 'ghost' tidak dikenal" in error for error in errors))

    def test_invalid_camera_target_is_reported(self):
        story = copy.deepcopy(self.example)
        story["shots"][0]["cam"] = "close missing"
        errors = validate_story(story)
        self.assertTrue(any("target kamera 'missing'" in error for error in errors))

    def test_bad_color_and_prop_type_are_reported(self):
        story = copy.deepcopy(self.example)
        story["cast"]["bobi"]["c"] = "orange"
        story["props"]["kue"]["k"] = ["cake"]
        errors = validate_story(story)
        self.assertTrue(any("cast.bobi.c harus warna hex" in error for error in errors))
        self.assertTrue(any("props.kue.k=" in error for error in errors))

    def test_malformed_types_return_errors_instead_of_crashing(self):
        story = copy.deepcopy(self.example)
        story["env"] = []
        story["mood"] = {}
        story["narrator"] = []
        story["shots"][0]["who"] = {}
        errors = validate_story(story)
        self.assertGreaterEqual(len(errors), 4)

    def test_invalid_action_coordinates_are_reported(self):
        story = copy.deepcopy(self.example)
        story["shots"][0]["do"].append("bobi go left 2")
        errors = validate_story(story)
        self.assertTrue(any("go memerlukan x z" in error for error in errors))

    def test_rounded_hair_styles_are_validated(self):
        story = copy.deepcopy(self.example)
        story["cast"]["bobi"]["hair"] = "unknown-cut"
        errors = validate_story(story)
        self.assertTrue(any("cast.bobi.hair tidak dikenal" in error for error in errors))

    def test_estimated_duration_cannot_exceed_one_hour(self):
        story = copy.deepcopy(self.example)
        story["shots"] = [
            {"say": "Durasi panjang.", "dur": 1800},
            {"say": "Durasi panjang.", "dur": 1800},
        ]
        errors = validate_story(story)
        self.assertTrue(any("maksimum 3600 detik" in error for error in errors))

    def test_exactly_one_hour_is_allowed(self):
        story = copy.deepcopy(self.example)
        story["shots"] = [{"say": "Durasi satu jam.", "dur": 3598.5}]
        self.assertFalse(any("melebihi batas maksimum" in error for error in validate_story(story)))

    def test_non_object_root_is_rejected(self):
        self.assertTrue(validate_story(["not a story"]))


if __name__ == "__main__":
    unittest.main()
