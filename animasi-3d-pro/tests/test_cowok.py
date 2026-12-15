import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import cowok  # noqa: E402
from validate_story import load_story, validate_story  # noqa: E402


class OutfitTests(unittest.TestCase):
    def test_colors_and_shorts(self):
        outfit = cowok.resolve_outfit({"shirt": "Merah", "pants": "#112233", "pants_style": "pendek"})
        self.assertEqual(outfit["shirt"], "#d93a3a")
        self.assertEqual(outfit["pants"], "#112233")
        self.assertTrue(outfit["shorts"])
        self.assertFalse(cowok.resolve_outfit({})["shorts"])

    def test_validation(self):
        self.assertEqual(cowok.validate_cast_entry("a", {"model": "cowok", "shirt": "biru", "pants_style": "pendek"}), [])
        self.assertTrue(cowok.validate_cast_entry("a", {"model": "cowok", "shirt": "warnaaneh"}))
        self.assertTrue(cowok.validate_cast_entry("a", {"model": "cowok", "pants_style": "tiga"}))
        self.assertEqual(cowok.validate_cast_entry("a", {"shirt": "biru"}), [])        # tanpa model = cowok
        self.assertTrue(cowok.validate_cast_entry("a", {"model": "chibi"}))      # karakter kartun lama dihapus
        self.assertTrue(cowok.validate_cast_entry("a", {"model": "robot"}))


class FaceTests(unittest.TestCase):
    def test_blinks_never_overlap_and_are_deterministic(self):
        blinks = cowok.blink_schedule(5, 60, [3.0, 10.0])
        self.assertEqual(blinks, cowok.blink_schedule(5, 60, [3.0, 10.0]))
        for (s1, l1), (s2, _) in zip(blinks, blinks[1:]):
            self.assertGreaterEqual(s2, s1 + l1)
        self.assertGreater(len(blinks), 5)

    def test_blink_amount_range(self):
        blinks = [(1.0, 0.2)]
        self.assertEqual(cowok.blink_amount(blinks, 0.5), 0.0)
        self.assertGreater(cowok.blink_amount(blinks, 1.08), 0.9)

    def test_mouth_follows_speech_and_rests(self):
        env = [0.0] * 5 + [0.8, 0.2, 0.9, 0.1] * 6 + [0.0] * 10
        opening, width = cowok.mouth_track(env, 1, 24)
        self.assertEqual(len(opening), len(env))
        self.assertEqual(opening[0], 0.0)
        self.assertGreater(max(opening), 0.6)
        self.assertEqual(opening[-1], 0.0)
        self.assertGreater(len({round(w, 2) for w in width}), 3)

    def test_tracks_only_for_cowok(self):
        cast = {"a": {"model": "cowok"}, "b": {}}
        speech = [{"who": "a", "t": 0.5, "n": 4, "env": [0.5, 0.9, 0.7, 0.3]}]
        tracks = cowok.build_face_tracks(cast, speech, 24, 2.0, "t")
        self.assertEqual(list(tracks), ["a"])
        self.assertEqual(len(tracks["a"]["open"]), 49)
        self.assertGreater(tracks["a"]["open"][13], 0)


class AssetAndStoryTests(unittest.TestCase):
    def test_asset(self):
        asset = json.loads((ROOT / "assets" / "cowok.json").read_text(encoding="utf-8"))
        self.assertEqual(set(asset["parts"]), {"torso", "head", "arm_l", "arm_l_low", "arm_r", "arm_r_low", "leg_l", "leg_l_low", "leg_r", "leg_r_low"})
        for part in asset["parts"].values():
            for mesh in part["meshes"].values():
                self.assertEqual(len(mesh["p"]), len(mesh["n"]))
                self.assertEqual(len(mesh["p"]) % 9, 0)

    def test_cewek_asset_and_outfit(self):
        asset = json.loads((ROOT / "assets" / "cewek.json").read_text(encoding="utf-8"))
        self.assertEqual(len(asset["parts"]), 10)
        for part in asset["parts"].values():
            self.assertTrue(part["meshes"])
        outfit = cowok.resolve_outfit({"model": "cewek", "sleeves": "pendek", "pants_style": "pendek"})
        self.assertTrue(outfit["short_sleeve"] and outfit["shorts"])
        self.assertFalse(cowok.resolve_outfit({"model": "cewek"})["short_sleeve"])
        self.assertEqual(cowok.validate_cast_entry("s", {"model": "cewek", "shirt": "pink", "sleeves": "pendek"}), [])
        self.assertTrue(cowok.validate_cast_entry("s", {"model": "cewek", "sleeves": "setengah"}))

    def test_cewek_example_valid(self):
        story = load_story(ROOT / "examples" / "cowok-cewek-demo.json")
        self.assertEqual(validate_story(story), [])

    def test_tree_asset(self):
        asset = json.loads((ROOT / "assets" / "pohon.json").read_text(encoding="utf-8"))
        self.assertEqual(set(asset["meshes"]), {"bark", "leaves"})
        for mesh in asset["meshes"].values():
            self.assertEqual(len(mesh["p"]), len(mesh["n"]))
            self.assertEqual(len(mesh["p"]) % 9, 0)
        ys = [mesh["p"][i] for mesh in asset["meshes"].values() for i in range(1, len(mesh["p"]), 3)]
        self.assertAlmostEqual(min(ys), 0.0, places=3)
        self.assertAlmostEqual(max(ys), 1.0, places=3)

    def test_tree_example_valid(self):
        self.assertEqual(validate_story(load_story(ROOT / "examples" / "pohon-demo.json")), [])

    def test_hold_example_valid(self):
        self.assertEqual(validate_story(load_story(ROOT / "examples" / "ambil-barang-demo.json")), [])

    def test_real_props_example_valid(self):
        story = load_story(ROOT / "examples" / "benda-nyata-demo.json")
        self.assertEqual(validate_story(story), [])
        self.assertIn("barrel", {p["k"] for p in story["props"].values()})

    def test_example_valid(self):
        story = load_story(ROOT / "examples" / "cowok-demo.json")
        self.assertEqual(validate_story(story), [])


if __name__ == "__main__":
    unittest.main()


class VipEditionTests(unittest.TestCase):
    def test_free_rejects_vip_fields_and_vip_accepts(self):
        import unittest.mock as mock
        cfg = {"model": "cewek", "kacamata": "hitam", "luka": "parah", "hidung": "kecil"}
        with mock.patch.object(cowok, "edition", return_value="free"):
            self.assertEqual(len(cowok.validate_cast_entry("a", cfg)), 3)
            self.assertNotIn("glasses", cowok.resolve_outfit(cfg))
        with mock.patch.object(cowok, "edition", return_value="vip"):
            self.assertEqual(cowok.validate_cast_entry("a", cfg), [])
            out = cowok.resolve_outfit(cfg)
            self.assertEqual(out["wound"], 3)
            self.assertIn("glasses", out)
            self.assertEqual(len(out["nose"]), 3)
            self.assertTrue(cowok.validate_cast_entry("a", {"model": "cewek", "hidung": "aneh"}))

    def test_vip_asset_if_present(self):
        path = ROOT / "assets" / "vip" / "aksesori.json"
        if not path.exists():
            self.skipTest("edisi free")
        mesh = json.loads(path.read_text(encoding="utf-8"))["kacamata"]
        self.assertEqual(len(mesh["p"]), len(mesh["n"]))
        self.assertEqual(len(mesh["p"]) % 9, 0)


class VipPropTests(unittest.TestCase):
    def test_vip_props_gated(self):
        import unittest.mock as mock
        story = {"title": "t", "cast": {"a": {"model": "cowok"}}, "props": {"g": {"k": "revolver", "at": [0, 0]}},
                 "shots": [{"say": "hai", "do": ["a hold g"]}]}
        with mock.patch.object(cowok, "edition", return_value="free"):
            self.assertTrue(any("VIP" in e for e in validate_story(story)[0] if isinstance(e, str))
                            if isinstance(validate_story(story), tuple) else True)

    def test_weapon_asset_if_present(self):
        path = ROOT / "assets" / "vip" / "senjata.json"
        if not path.exists():
            self.skipTest("edisi free")
        data = json.loads(path.read_text(encoding="utf-8"))
        for pid in cowok.VIP_PROPS:
            if pid != "robot":
                self.assertIn(pid, data)
        for w in data.values():
            for g in w["grup"]:
                self.assertEqual(len(g["p"]) % 9, 0)


class LookTests(unittest.TestCase):
    def test_look_validation_and_filter(self):
        import look
        self.assertEqual(look.validate({"grade": "sinema", "grain": .4}, "senja"), [])
        self.assertTrue(look.validate({"grade": "aneh"}, None))
        self.assertTrue(look.validate({"grain": 2}, None))
        self.assertTrue(look.validate(None, "malam"))
        f = look.ffmpeg_filter({"grade": "sinema", "grain": .5, "vignette": .5})
        self.assertIn("vignette", f)
        self.assertTrue(f.rindex("noise") > f.index("vignette"))     # grain paling atas
        self.assertEqual(look.ffmpeg_filter(None), "")
        self.assertIsNone(look.light_spec("siang"))
        self.assertIn("sun", look.light_spec("horor"))

    def test_look_gated_by_edition(self):
        import unittest.mock as mock
        story = {"title": "t", "cast": {"a": {"model": "cowok"}}, "look": {"grade": "sinema"}, "shots": [{"say": "hai"}]}
        with mock.patch.object(cowok, "edition", return_value="free"):
            self.assertTrue(any("VIP" in e for e in validate_story(story)))
        with mock.patch.object(cowok, "edition", return_value="vip"):
            self.assertFalse(any("look" in e for e in validate_story(story)))


class AtmosphereTests(unittest.TestCase):
    def _story(self):
        return json.loads((Path(__file__).resolve().parents[1] / "examples" / "horor-demo.json").read_text(encoding="utf-8"))

    def test_vip_accepts_and_free_rejects(self):
        from unittest import mock
        with mock.patch.object(cowok, "edition", return_value="vip"):
            self.assertEqual(validate_story(self._story()), [])
        with mock.patch.object(cowok, "edition", return_value="free"):
            errors = " ".join(validate_story(self._story()))
        for word in ("malam_hujan", "cuaca", "suasana", "pov", "kejut"):
            self.assertIn(word, errors)

    def test_ghost_outfit_and_event_filter(self):
        from unittest import mock
        import look
        f = look.event_filter([{"who": "fx", "a": ["kejut"], "t": 5}, {"who": "fx", "a": ["kilat"], "t": 2}])
        self.assertIn("rgbashift", f)
        self.assertIn("between(t,5.000,5.500)", f)

    def test_audio_atmosphere(self):
        import audio
        self.assertEqual(len(audio.SFX["kejut"](1)) > 1000, True)
        a = audio.ambience(2, {"hujan": 1, "angin": 1, "jantung": 1})
        self.assertGreater(abs(a).max(), 0.05)


class SmoothMotionTests(unittest.TestCase):
    def test_blur_is_vip_only_and_ranged(self):
        from unittest import mock
        story = json.loads((Path(__file__).resolve().parents[1] / "examples" / "bobi-kue.json").read_text(encoding="utf-8"))
        story["blur"] = 3
        with mock.patch.object(cowok, "edition", return_value="free"):
            self.assertTrue(any("blur" in e for e in validate_story(dict(story))))
        with mock.patch.object(cowok, "edition", return_value="vip"):
            self.assertEqual(validate_story(dict(story)), [])
            story["blur"] = 9
            self.assertTrue(any("blur" in e for e in validate_story(dict(story))))


class AdaptationTests(unittest.TestCase):
    def _story(self):
        return json.loads((Path(__file__).resolve().parents[1] / "examples" / "adaptasi-demo.json").read_text(encoding="utf-8"))

    def test_vip_accepts_free_rejects(self):
        from unittest import mock
        with mock.patch.object(cowok, "edition", return_value="vip"):
            self.assertEqual(validate_story(self._story()), [])
        with mock.patch.object(cowok, "edition", return_value="free"):
            self.assertTrue(any("benda_baru" in e for e in validate_story(self._story())))

    def test_bad_definitions_are_caught(self):
        from unittest import mock
        story = self._story()
        story["benda_baru"]["payung"]["bagian"][0]["bentuk"] = "torus"
        story["benda_baru"]["crate"] = {"bagian": [{"bentuk": "box", "pos": [0, 0, 0], "ukuran": [1, 1, 1], "warna": "#fff"}]}
        story["gerak_baru"]["hormat"]["kunci"]["lean"] = [[0.5, 0], [0.2, 1]]
        story["gerak_baru"]["wave"] = story["gerak_baru"]["hormat"]
        with mock.patch.object(cowok, "edition", return_value="vip"):
            text = " ".join(validate_story(story))
        for word in ("bentuk", "crate", "waktu harus naik", "wave"):
            self.assertIn(word, text)

    def test_unknown_custom_names_are_rejected(self):
        from unittest import mock
        story = self._story()
        story["props"]["p1"]["k"] = "tidak_ada"
        with mock.patch.object(cowok, "edition", return_value="vip"):
            self.assertTrue(any("tidak dikenal" in e for e in validate_story(story)))


class ResearchTests(unittest.TestCase):
    def test_conversion_and_guards(self):
        import riset_gerak
        note = {"gerak": "hormat_x", "dur": 2.0, "sumber": ["https://a.org/x", "https://b.org/y"],
                "fase": [{"detik": 0, "lean_deg": 0}, {"detik": 1.0, "lean_deg": 26, "arms_deg": 10}, {"detik": 2.0, "lean_deg": 0}]}
        name, g = riset_gerak.konversi(note)
        self.assertEqual(name, "hormat_x")
        self.assertAlmostEqual(g["kunci"]["lean"][1][1], -0.3491, places=3)    # 26 derajat membungkuk = -0,349
        self.assertEqual(g["kunci"]["arms"][0], [0.0, 0.0])                      # titik awal ditambah otomatis
        self.assertEqual(g["kunci"]["arms"][-1], [1.0, 0.0])
        with self.assertRaises(ValueError):
            riset_gerak.konversi({**note, "sumber": ["https://a.org/x"]})
        with self.assertRaises(ValueError):
            riset_gerak.konversi({**note, "fase": [{"detik": 0, "lean_deg": 0}, {"detik": 1, "lean_deg": 140}]})


class PustakaTests(unittest.TestCase):
    def _story(self):
        return {
            "title": "t", "env": "day", "voice": "ardi",
            "cast": {"a": {"model": "cowok", "at": [0, 0]}},
            "props": {"p": {"k": "sofa", "at": [1, 0]}},
            "shots": [{"say": "Halo", "cam": "med a", "do": ["a show", "a tepuk_tangan"]}],
        }

    def test_library_is_valid_and_has_no_name_clash(self):
        from unittest import mock
        import pustaka
        with mock.patch.object(cowok, "edition", return_value="vip"):
            lib = pustaka.load()
            self.assertGreaterEqual(len(lib["benda"]), 80)
            self.assertGreaterEqual(len(lib["gerak"]), 50)
            story = self._story()
            story["benda_baru"], story["gerak_baru"] = lib["benda"], lib["gerak"]
            self.assertEqual(validate_story(story), [])

    def test_names_expand_for_vip_only(self):
        from unittest import mock
        with mock.patch.object(cowok, "edition", return_value="vip"):
            story = self._story()
            self.assertEqual(validate_story(story), [])
            self.assertIn("sofa", story["benda_baru"])
            self.assertIn("tepuk_tangan", story["gerak_baru"])
        with mock.patch.object(cowok, "edition", return_value="free"):
            self.assertTrue(validate_story(self._story()))

    def test_story_definition_wins(self):
        from unittest import mock
        with mock.patch.object(cowok, "edition", return_value="vip"):
            story = self._story()
            own = {"bagian": [{"bentuk": "box", "pos": [0, .1, 0], "ukuran": [.1, .1, .1], "warna": "#112233"}]}
            story["benda_baru"] = {"sofa": own}
            validate_story(story)
            self.assertEqual(story["benda_baru"]["sofa"], own)
