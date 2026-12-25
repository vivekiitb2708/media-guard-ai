import io
import math
from pathlib import Path
import struct
import tempfile
import unittest

from mediaguard import scanner as mediaguard
from mediaguard import audio as mg_audio
import samples


def measure(values, channels=1):
    return mg_audio.measure(io.BytesIO(struct.pack(f"<{len(values)}f", *values)), channels, 48000)


class AudioTests(unittest.TestCase):
    def test_single_peak_and_alternating_sign(self):
        self.assertEqual(measure([0, 1, 0, -1, 1, -1])["clip_runs"], [0])

    def test_stereo_separation(self):
        m = measure([0, -1, 0, -1, 0, -1, 0, -1], 2)
        self.assertEqual(m["clip_runs"], [0, 1])
        self.assertEqual(m["first_clip_s"], [None, 0])
        self.assertEqual(mg_audio.flags(m, 6), ["clip_risk", "stereo_imbalance"])

    def test_read_boundary(self):
        m = measure([0]*16383 + [1, 1, 1, 1, 0, -1, -1, -1])
        self.assertEqual(m["clip_runs"], [2])
        self.assertAlmostEqual(m["first_clip_s"][0], 16383/48000, places=5)
        self.assertAlmostEqual(m["last_clip_s"][0], 16391/48000, places=5)

    def test_silent_and_balanced(self):
        for vals in ([0,0], [.5,-.5]):
            self.assertEqual(mg_audio.flags(measure(vals, 2), 6), [])

    def test_threshold(self):
        m = measure([.5,.25], 2)
        self.assertEqual(mg_audio.flags(m, 6.021), [])
        self.assertEqual(mg_audio.flags(m, 6), ["stereo_imbalance"])

    def test_non_finite(self):
        with self.assertRaises(ValueError):
            measure([math.nan])

    def test_missing_loudness(self):
        with self.assertRaises(ValueError):
            mg_audio.summary("")

    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            samples.build(tmp)
            row = mediaguard.scan(Path(tmp)/"stereo-check.wav")
            m = row["audio_metrics"]
            self.assertEqual(row["flags"], ["clip_risk", "stereo_imbalance"])
            self.assertEqual(m["first_clip_s"], [1.0, None])
            self.assertAlmostEqual(m["left_minus_right_db"], 12.04, delta=.05)
            self.assertAlmostEqual(m["integrated_lufs"], -11.5, delta=.6)
            self.assertGreaterEqual(m["true_peak_dbtp"], 0)
