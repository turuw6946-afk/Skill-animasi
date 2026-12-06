import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "blender_render.py"


class FakeVector(tuple):
    def __new__(cls, values):
        return super().__new__(cls, values)


def load_renderer_module():
    handlers = types.ModuleType("bpy.app.handlers")
    handlers.persistent = lambda function: function
    app = types.ModuleType("bpy.app")
    app.__path__ = []
    app.handlers = handlers
    bpy = types.ModuleType("bpy")
    bpy.__path__ = []
    bpy.app = app
    mathutils = types.ModuleType("mathutils")
    mathutils.Vector = FakeVector
    spec = importlib.util.spec_from_file_location("blender_renderer_test_module", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"bpy": bpy, "bpy.app": app, "bpy.app.handlers": handlers, "mathutils": mathutils}):
        spec.loader.exec_module(module)
    return module


renderer = load_renderer_module()


class BlenderLogicTests(unittest.TestCase):
    def test_prop_spin_integrates_then_stops_without_time_drift(self):
        events = [
            {"t": 1.0, "who": "coin", "v": "spin", "a": ["2"]},
            {"t": 3.0, "who": "coin", "v": "stop", "a": []},
        ]
        state = renderer._prop_state_at("coin", 4.0, {"s": 1, "hide": True}, events)
        self.assertAlmostEqual(state[2], 4.0)
        self.assertFalse(state[0])

    def test_prop_visibility_scale_bob_and_shake_follow_events(self):
        config = {"s": 0.8, "hide": True}
        events = [
            {"t": 0.5, "who": "gift", "v": "show", "a": []},
            {"t": 1.0, "who": "gift", "v": "grow", "a": ["1.4"]},
            {"t": 1.5, "who": "gift", "v": "bob", "a": []},
            {"t": 2.0, "who": "gift", "v": "shake", "a": []},
        ]
        visible, scale, _, bob, shake_time = renderer._prop_state_at("gift", 2.2, config, events)
        self.assertTrue(visible)
        self.assertAlmostEqual(scale, 1.4)
        self.assertTrue(bob)
        self.assertEqual(shake_time, 2.0)

    def test_character_state_respects_hide_show_and_face_events(self):
        config = {"hide": True, "face": "neutral"}
        events = [
            {"t": 1.0, "who": "bobi", "v": "show", "a": []},
            {"t": 2.0, "who": "bobi", "v": "face", "a": ["happy"]},
            {"t": 3.0, "who": "bobi", "v": "fall", "a": []},
        ]
        visible, expression, _, fall_time = renderer._char_state_at("bobi", 3.2, config, events)
        self.assertTrue(visible)
        self.assertEqual(expression, "happy")
        self.assertEqual(fall_time, 3.0)

    def test_point_action_accepts_character_or_coordinate_targets(self):
        named = renderer._char_state_at("bobi", 1.0, {}, [{"t": 0.5, "who": "bobi", "v": "point", "a": ["mimi"]}])
        coordinates = renderer._char_state_at("bobi", 1.0, {}, [{"t": 0.5, "who": "bobi", "v": "point", "a": ["1.5", "-0.5"]}])
        self.assertEqual(named[2], "mimi")
        self.assertEqual(coordinates[2], (1.5, -0.5))

    def test_coordinate_effect_target_maps_to_world_position(self):
        position = renderer._target_position((2.0, -0.5, 1.0), {}, {})
        self.assertEqual(position, (2.0, -0.5, 1.0))

    def test_movement_track_is_smooth_and_reaches_its_target(self):
        characters = {"bobi": {"initial": [0.0, 0.0, 0.0]}}
        props = {}
        events = [{"t": 1.0, "who": "bobi", "v": "go", "a": ["2", "0", "2"]}]
        char_tracks, _ = renderer.build_tracks({"events": events}, characters, props)
        track = char_tracks["bobi"]
        start = renderer.sample_tracks(characters["bobi"]["initial"], track, 1.01)
        midpoint = renderer.sample_tracks(characters["bobi"]["initial"], track, 2.0)
        endpoint = renderer.sample_tracks(characters["bobi"]["initial"], track, 3.0)
        self.assertLess(start[0], 0.001)  # gentle takeoff: near-zero initial velocity
        self.assertEqual(midpoint, [1.0, 0.0, 0.0])
        self.assertEqual(endpoint, [2.0, 0.0, 0.0])
        self.assertAlmostEqual(renderer.smooth(0), 0.0)
        self.assertAlmostEqual(renderer.smooth(1), 1.0)


if __name__ == "__main__":
    unittest.main()
