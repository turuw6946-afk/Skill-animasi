import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from make import _shift_voice_setting, blender_sfx, build_voice_profiles, slugify, write_captions  # noqa: E402


class MakeHelpersTests(unittest.TestCase):
    def test_mascot_caption_style_has_impact_white_outline_and_speaker_badge(self):
        import tempfile
        from pathlib import Path

        timeline = [{
            "tts": {"words": [{"t0": 0.0, "t1": 0.4, "w": "Joget!"}]},
            "t0": 0.0, "lead": 0.0, "i": 0,
            "source": {"say": "Joget!", "who": "raka"}, "speaker": "raka",
        }]
        with tempfile.TemporaryDirectory() as directory:
            _, _, ass_path = write_captions(
                Path(directory), "Tes", {"caption_style": "mascot"}, timeline, 1080, 1920,
            )
            ass = ass_path.read_text(encoding="utf-8")
        self.assertIn("Style: D,Impact,96,", ass)
        self.assertIn("Style: Tag,Arial,", ass)
        self.assertIn("{\\rTag\\an2}RAKA{\\rD\\an2}\\N", ass)
        self.assertIn("JOGET", ass)
        self.assertNotIn("&H4DE1FF&", ass)

    def test_slugify_transliterates_title(self):
        self.assertEqual(slugify("Kue & Bintang!"), "kue-bintang")

    def test_voice_setting_offsets_parse_digits_and_clamp(self):
        self.assertEqual(_shift_voice_setting("+4%", "%", 3, -99, 99), "+7%")
        self.assertEqual(_shift_voice_setting("-5Hz", "Hz", 10, -1000, 1000), "+5Hz")
        self.assertEqual(_shift_voice_setting("+98%", "%", 5, -99, 99), "+99%")

    def test_auto_voice_profiles_give_each_character_a_distinct_style(self):
        cast = {"bobi": {}, "mimi": {}, "toto": {}, "lili": {}}
        profiles = build_voice_profiles(cast, {}, "ardi", "+4%", "+0Hz", "auto")
        self.assertEqual(profiles["bobi"], {"voice": "ardi", "rate": "+4%", "pitch": "+0Hz"})
        self.assertEqual(profiles["mimi"], {"voice": "gadis", "rate": "+4%", "pitch": "+0Hz"})
        styles = {(item["voice"], item["rate"], item["pitch"]) for item in profiles.values()}
        self.assertEqual(len(styles), len(cast))
        self.assertEqual(profiles, build_voice_profiles(cast, {}, "ardi", "+4%", "+0Hz", "auto"))

    def test_explicit_character_voice_overrides_auto_assignment(self):
        profiles = build_voice_profiles(
            {"bobi": {}, "mimi": {}}, {"mimi": "id-ID-GadisNeural"},
            "ardi", "+4%", "+0Hz", "auto",
        )
        self.assertEqual(profiles["bobi"]["voice"], "ardi")
        self.assertEqual(profiles["mimi"]["voice"], "id-ID-GadisNeural")
        self.assertEqual(profiles["mimi"]["rate"], "+4%")
        self.assertEqual(profiles["mimi"]["pitch"], "+0Hz")

    def test_automatic_assignment_avoids_an_explicit_voice_profile_collision(self):
        profiles = build_voice_profiles(
            {"mimi": {}, "bobi": {}}, {"mimi": "id-ID-GadisNeural"},
            "ardi", "+4%", "+0Hz", "auto",
        )
        self.assertEqual(profiles["mimi"]["voice"], "id-ID-GadisNeural")
        self.assertEqual(profiles["bobi"], {"voice": "gadis", "rate": "+4%", "pitch": "+8Hz"})

    def test_elevenlabs_requires_explicit_voice_ids_to_vary_characters(self):
        profiles = build_voice_profiles(
            {"bobi": {}, "mimi": {}}, {"bobi": "eleven:voice-b", "mimi": "eleven:voice-m"},
            "eleven:narrator", "+4%", "+0Hz", "eleven",
        )
        self.assertEqual(profiles["bobi"]["voice"], "eleven:voice-b")
        self.assertEqual(profiles["mimi"]["voice"], "eleven:voice-m")
        self.assertEqual(profiles["mimi"]["pitch"], "+0Hz")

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
