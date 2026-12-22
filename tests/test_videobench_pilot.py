"""Test archive extraction without gated data or credentials."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import warnings
from zipfile import ZipFile

from benchmark.videobench_pilot import extract_pilot, pilot_paths


class PilotArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.archive = self.root / "action.zip"
        self.media = self.root / "media"
        self.path = "action/model/clip.mp4"

    def write_archive(self, entries):
        with ZipFile(self.archive, "w") as z:
            for name, data in entries:
                z.writestr(name, data)

    def test_extract_only_listed_videos_with_or_without_action_prefix(self):
        other = "action/second/clip.mp4"
        self.write_archive([(self.path, b"one"), ("second/clip.mp4", b"two"),
                            ("../unexpected.pkl", b"never extract")])
        extract_pilot(self.archive, [self.path, other], self.media)
        self.assertEqual((self.media / self.path).read_bytes(), b"one")
        self.assertEqual((self.media / other).read_bytes(), b"two")
        self.assertEqual(len(list(self.media.rglob("*.mp4"))), 2)
        self.assertFalse((self.root / "unexpected.pkl").exists())

    def test_missing_or_ambiguous_member_fails_without_partial_output(self):
        self.write_archive([(self.path, b"one")])
        with self.assertRaisesRegex(ValueError, "Missing or ambiguous"):
            extract_pilot(self.archive, [self.path, "action/missing/clip.mp4"], self.media)
        self.assertFalse(self.media.exists())
        self.write_archive([(self.path, b"one"), ("model/clip.mp4", b"two")])
        with self.assertRaisesRegex(ValueError, "Missing or ambiguous"):
            extract_pilot(self.archive, [self.path], self.media)

    def test_duplicate_member_is_rejected(self):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            self.write_archive([(self.path, b"one"), (self.path, b"two")])
        with self.assertRaisesRegex(ValueError, "Missing or ambiguous"):
            extract_pilot(self.archive, [self.path], self.media)

    def test_rejects_traversal_and_non_video(self):
        self.write_archive([("../clip.mp4", b"one")])
        for path in ("../clip.mp4", "action/../clip.mp4", "action/model/code.pkl"):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "Invalid pilot path"):
                extract_pilot(self.archive, [path], self.media)

    def test_annotation_must_match_pinned_source(self):
        annotation = self.root / "test.json"
        annotation.write_text("[]")
        with self.assertRaisesRegex(ValueError, "pinned upstream Git blob"):
            pilot_paths(annotation)


if __name__ == "__main__":
    unittest.main()
