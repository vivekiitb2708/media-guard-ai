import unittest
import numpy as np
from mg_temporal import analyze


class NearTests(unittest.TestCase):
    def test_sparse_changes_and_motion(self):
        a = np.zeros((5, 3, 4), dtype=np.uint8)
        a[1, 0, 0] = 3
        a[3:, 0, 0] = 4
        r = analyze(a)
        self.assertEqual(r["nearRepeats"], [1, 2])
        self.assertEqual(r["repeats"], [4])
        self.assertEqual(r["consistency"], 75)

    def test_uniform_motion_and_uint8_edges(self):
        a = np.array([0,255,254,253], dtype=np.uint8).reshape(4,1,1)
        self.assertEqual(analyze(a)["nearRepeats"], [])
