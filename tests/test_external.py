"""Tests for source integrity, human-label evaluation, and native cadence."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from benchmark.external import evaluate
from benchmark.human_eval import annotations, pairwise
from mediaguard.temporal import analyze, decode


class ExternalTests(unittest.TestCase):
    def test_checksum_rejection_before_decode(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "x.mp4").write_bytes(b"not a video")
            manifest = {"clips": [{"id": "x", "path": "x.mp4", "sha256": "0"*64}]}
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                evaluate(manifest, root)

    def test_native_cadence_does_not_invent_repeats(self):
        with TemporaryDirectory() as folder:
            clip = Path(folder) / "native.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "testsrc=size=320x180:rate=8:duration=2",
                            "-c:v", "mpeg4", "-threads", "1", str(clip)], check=True)
            sampled = analyze(decode(clip))
            native = analyze(decode(clip, native=True), hz=None)
            self.assertEqual(native["samples"], 16)
            self.assertEqual(sampled["samples"], 24)
            self.assertEqual(native["repeats"], [])
            self.assertTrue(sampled["repeats"])
            self.assertIsNone(native["hz"])

    def test_pairwise_counts_human_and_detector_ties(self):
        rows = [
            {"item": 0, "rating": 5, "score": 1},
            {"item": 0, "rating": 4, "score": 1},
            {"item": 0, "rating": 2, "score": 0},
            {"item": 0, "rating": 2, "score": 2},
            {"item": 1, "rating": 1, "score": 1},
        ]
        self.assertEqual(pairwise(rows, "score"), {
            "pairs": 5, "correct": 2, "wrong": 2, "detector_ties": 1,
            "excluded_human_ties": 1, "agreement": .5, "constant_baseline": .5
        })
        self.assertIsNone(pairwise(rows[-1:], "score")["agreement"])

    def test_missing_rater_slots(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("a.mp4", "b.mp4"):
                (root / name).touch()
            data = [{"videos": {"a": "a.mp4", "b": "b.mp4"},
                     "human_anno": {"a": [4, 0, 5], "b": [2, 0, 4]}}]
            path = root / "annotations.json"
            path.write_text(json.dumps(data))
            rows = annotations(path, root)
            self.assertEqual([r["rating"] for r in rows], [4.5, 3.0])
            self.assertEqual([r["excluded_zero_ratings"] for r in rows], [1, 1])
            data[0]["human_anno"]["b"][1] = 3
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "partial-zero"):
                annotations(path, root)

    def test_annotation_validation(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "a.mp4"
            path.touch()
            data = [{"videos": {"a": "a.mp4"}, "human_anno": {"a": [4, 5]}}]
            annotation = root / "annotations.json"
            annotation.write_text(json.dumps(data))
            row = annotations(annotation, root)[0]
            self.assertEqual(row["rating"], 4.5)
            self.assertEqual(row["rating_count"], 2)
            data[0]["videos"]["a"] = "../a.mp4"
            annotation.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "Invalid relative"):
                annotations(annotation, root)
            data[0]["videos"]["a"] = "a.mp4"
            data[0]["human_anno"]["a"] = [6]
            annotation.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "Invalid 0"):
                annotations(annotation, root)
            data[0]["human_anno"]["a"] = [4]
            path.unlink()
            annotation.write_text(json.dumps(data))
            with self.assertRaisesRegex(FileNotFoundError, "Missing annotated"):
                annotations(annotation, root)


if __name__ == "__main__":
    unittest.main()
