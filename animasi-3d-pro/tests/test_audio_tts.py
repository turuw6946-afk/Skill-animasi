import math
import sys
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
