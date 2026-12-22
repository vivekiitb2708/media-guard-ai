"""Validate the immutable, independently rated pilot result snapshot."""
import json
from pathlib import Path
import unittest

from benchmark.human_eval import ANNOTATION_BLOB, ANNOTATION_REVISION, pairwise

SNAPSHOT = Path(__file__).resolve().parents[1] / "benchmark" / "videobench_pilot_results.json"


class VideoBenchSnapshotTests(unittest.TestCase):
    def test_verified_shape_and_pairwise_counts(self):
        report = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
        rows = report["rows"]
        self.assertEqual(report["upstream_blob"], ANNOTATION_BLOB)
        self.assertEqual(report["upstream_revision"], ANNOTATION_REVISION)
        self.assertEqual((report["items"], report["clips"], report["limit"]), (10, 70, 10))
        self.assertEqual(len(rows), 70)
        self.assertEqual(len({r["video"] for r in rows}), 70)
        self.assertEqual(len({r["sha256"] for r in rows}), 70)
        self.assertEqual(len({r["model"] for r in rows}), 7)
        self.assertEqual(sum(r["rating_count"] for r in rows), 266)
        self.assertEqual(sum(r["excluded_zero_ratings"] for r in rows), 14)
        for metric, result in report["metrics"].items():
            with self.subTest(metric=metric):
                self.assertEqual(pairwise(rows, metric), result)
                self.assertEqual(result["pairs"], 192)
                self.assertEqual(result["detector_ties"], 192)
                self.assertEqual(result["excluded_human_ties"], 18)
                self.assertEqual(result["agreement"], result["constant_baseline"])


if __name__ == "__main__":
    unittest.main()
