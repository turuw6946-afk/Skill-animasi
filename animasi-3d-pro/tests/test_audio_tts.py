import math
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import audio  # noqa: E402
import tts  # noqa: E402


class AudioAndTtsTests(unittest.TestCase):
    def test_lowpass_preserves_length_and_is_finite_for_large_kernel(self):
        samples = np.array([1.0, -0.5, 0.25], dtype=np.float32)
        result = audio.lp(samples, 200)
        self.assertEqual(result.shape, samples.shape)
        self.assertTrue(np.isfinite(result).all())

    def test_mix_is_byte_deterministic_for_identical_inputs(self):
        voice = np.zeros(audio.SR // 5, dtype=np.float32)
        cues = [{"t": 0.05, "k": "land"}, {"t": 0.1, "k": "confetti"}]
        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "first.wav"
            second = Path(directory) / "second.wav"
            audio.mix(voice, cues, 0.5, "fun", first)
            # Advance the module RNG between renders; mix() must isolate runs.
            audio.s_land()
            audio.mix(voice, cues, 0.5, "fun", second)
            self.assertEqual(first.read_bytes(), second.read_bytes())

    def test_mix_rejects_nonpositive_or_nonfinite_duration(self):
        with tempfile.TemporaryDirectory() as directory:
            for duration in (0, -1, float("inf"), float("nan")):
                with self.subTest(duration=duration), self.assertRaises(ValueError):
                    audio.mix(np.zeros(1), [], duration, "fun", Path(directory) / "bad.wav")

    def test_lowpass_reduces_a_step_edge(self):
        samples = np.r_[np.zeros(100, dtype=np.float32), np.ones(100, dtype=np.float32)]
        result = audio.lp(samples, 21)
        self.assertEqual(len(result), len(samples))
        self.assertGreater(result[95], 0.0)
        self.assertLess(result[95], 0.5)
        self.assertGreater(result[-1], 0.9)

    def test_envelope_is_finite_on_exact_frame_boundary(self):
        samples = np.ones(tts.SR, dtype=np.float32)
        envelope = tts.envelope(samples, 30)
        self.assertEqual(len(envelope), 30)
        self.assertTrue(all(math.isfinite(value) for value in envelope))

    def test_silent_envelope_is_zero(self):
        self.assertEqual(tts.envelope(np.zeros(4410, dtype=np.float32), 30), [0.0] * 3)

    def test_estimated_words_are_monotonic(self):
        words = tts.est_words("Halo dunia! Ini tes.", 2.0)
        self.assertEqual(len(words), 4)
        for previous, current in zip(words, words[1:]):
            self.assertLessEqual(previous["t0"], current["t0"])
            self.assertLessEqual(previous["t1"], current["t1"])

    def test_espeak_controls_preserve_per_character_rate_and_pitch(self):
        self.assertEqual(tts._espeak_controls("+4%", "+0Hz", "ardi"), (161, 50))
        self.assertEqual(tts._espeak_controls("+4%", "+0Hz", "gadis"), (161, 55))
        self.assertEqual(tts._espeak_controls("-10%", "-20Hz", "ardi"), (140, 40))
        self.assertEqual(tts._espeak_controls("+999%", "+1000Hz", "gadis"), (450, 99))

    def test_auto_provider_order_only_tries_eleven_with_voice_id_and_key(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(tts._provider_order("auto", "eleven:voice-a"), ["edge", "espeak", "silent"])
        with patch.dict("os.environ", {"ELEVEN_API_KEY": "test"}, clear=True):
            self.assertEqual(
                tts._provider_order("auto", "eleven:voice-a"),
                ["eleven", "edge", "espeak", "silent"],
            )
            self.assertEqual(tts._provider_order("edge", "eleven:voice-a"), ["edge"])

    def test_cached_line_rebuilds_mouth_envelope_when_fps_changes(self):
        text = "Halo dunia ini tes cache."
        with tempfile.TemporaryDirectory() as directory:
            draft = tts.synth(text, "ardi", directory, 24, provider="silent")
            final = tts.synth(text, "ardi", directory, 30, provider="silent")
            seconds = len(tts._load(final["wav"])) / tts.SR
            self.assertEqual(len(draft["env"]), math.ceil(seconds * 24))
            self.assertEqual(len(final["env"]), math.ceil(seconds * 30))
            self.assertEqual(final["fps"], 30)
            # A second 30 fps run reuses the refreshed cache unchanged.
            self.assertEqual(tts.synth(text, "ardi", directory, 30, provider="silent")["env"], final["env"])

    def test_edge_retry_does_not_duplicate_word_boundaries(self):
        attempts = {"count": 0}

        class FakeCommunicate:
            def __init__(self, *args, **kwargs):
                pass

            async def stream(self):
                attempts["count"] += 1
                yield {"type": "WordBoundary", "offset": 0, "duration": 5_000_000, "text": "Halo"}
                if attempts["count"] == 1:
                    raise RuntimeError("koneksi putus")
                yield {"type": "audio", "data": b"x"}
                yield {"type": "WordBoundary", "offset": 5_000_000, "duration": 5_000_000, "text": "dunia"}

        fake_module = types.SimpleNamespace(Communicate=FakeCommunicate)
        with tempfile.TemporaryDirectory() as directory, patch.dict(sys.modules, {"edge_tts": fake_module}):
            words = tts._edge("Halo dunia", "id-ID-ArdiNeural", "+0%", "+0Hz", str(Path(directory) / "x.mp3"))
        self.assertEqual(attempts["count"], 2)
        self.assertEqual([word["w"] for word in words], ["Halo", "dunia"])


if __name__ == "__main__":
    unittest.main()
