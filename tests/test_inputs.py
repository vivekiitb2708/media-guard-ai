"""Regressions for batch inputs, rotated video and error reporting."""
import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from mediaguard import scanner as mg


def make(path, size="320x180"):
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=s={size}:r=12:d=1",
                    "-f", "lavfi", "-i", "sine=440:d=1", "-c:v", "mpeg4", "-c:a", "aac", str(path)],
                   check=True)


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = mg.main([str(a) for a in args])
    return code, json.loads(out.getvalue()), err.getvalue()


class InputTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name).resolve()

    def test_folder_scans_media_recursively_and_ignores_the_rest(self):
        (self.folder / "v2").mkdir()
        (self.folder / ".cache").mkdir()
        make(self.folder / "b.mp4")
        make(self.folder / "v2" / "A.MP4")
        make(self.folder / ".cache" / "hidden.mp4")
        (self.folder / "notes.txt").write_text("not media")
        code, report, _ = run(self.folder)
        self.assertEqual([f["name"] for f in report["files"]], ["b.mp4", "A.MP4"])
        self.assertEqual(code, 0)

    def test_file_inside_a_listed_folder_is_scanned_once(self):
        make(self.folder / "a.mp4")
        _, report, _ = run(self.folder / "a.mp4", self.folder)
        self.assertEqual(len(report["files"]), 1)

    def test_empty_folder_is_an_error_not_a_pass(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            mg.main([str(self.folder)])
        self.assertEqual(caught.exception.code, 2)

    def test_same_names_are_distinguished_by_parent_folder(self):
        paths = [Path("/p/x/v.mp4"), Path("/p/y/v.mp4"), Path("/p/x/solo.mp4")]
        self.assertEqual(mg.labels(paths), ["x/v.mp4", "y/v.mp4", "solo.mp4"])

    def test_same_names_use_as_few_folders_as_needed(self):
        paths = [Path("/client/a/final/v.mp4"), Path("/client/b/final/v.mp4")]
        self.assertEqual(mg.labels(paths), ["a/final/v.mp4", "b/final/v.mp4"])

    def test_error_reason_is_reported_without_the_local_path(self):
        bad = self.folder / "bad.mp4"
        bad.write_bytes(b"not a video")
        code, report, err = run(bad, self.folder / "gone.mp4")
        self.assertEqual(code, 2)
        self.assertIn("decode", report["files"][0]["error"])
        self.assertEqual(report["files"][1]["error"], "File not found")
        self.assertNotIn(self.folder.name, json.dumps(report))
        self.assertIn("bad.mp4", err)

    def test_missing_decoder_is_named(self):
        make(self.folder / "a.mp4")
        with patch("mediaguard.scanner.subprocess.run", side_effect=FileNotFoundError("ffprobe")):
            _, report, _ = run(self.folder / "a.mp4")
        self.assertIn("FFmpeg", report["files"][0]["error"])

    def test_unexpected_error_text_stays_out_of_the_report(self):
        make(self.folder / "a.mp4")
        with patch("mediaguard.scanner.scan", side_effect=ValueError("secret /home/me/client")):
            _, report, _ = run(self.folder / "a.mp4")
        self.assertNotIn("secret", json.dumps(report))


class RotationTests(unittest.TestCase):
    def test_display_size(self):
        base = {"width": 1920, "height": 1080}
        for angle, size in ((0, (1920, 1080)), (90, (1080, 1920)), (-90, (1080, 1920)),
                            (180, (1920, 1080)), (270, (1080, 1920))):
            row = {**base, "side_data_list": [{"rotation": angle}]}
            self.assertEqual(mg.display_size(row), (*size, angle), angle)
        self.assertEqual(mg.display_size(base), (1920, 1080, 0))
        self.assertEqual(mg.display_size({**base, "tags": {"rotate": "90"}}), (1080, 1920, 90))

    def test_rotated_phone_clip_is_judged_as_displayed(self):
        with tempfile.TemporaryDirectory() as temp:
            flat, phone = Path(temp) / "flat.mp4", Path(temp) / "phone.mp4"
            make(flat)
            subprocess.run(["ffmpeg", "-v", "error", "-display_rotation", "90", "-i", str(flat),
                            "-c", "copy", str(phone)], check=True)
            portrait = {"min_width": 180, "min_height": 320}
            row = mg.scan(phone, portrait)
            self.assertNotIn("resolution", row["flags"])
            self.assertEqual((row["video"]["display_width"], row["video"]["display_height"]), (180, 320))
            self.assertEqual((row["video"]["width"], row["video"]["height"]), (320, 180))
            # The same file must fail a landscape requirement, and the flat one a portrait one.
            self.assertIn("resolution", mg.scan(phone, {"min_width": 320, "min_height": 180})["flags"])
            self.assertIn("resolution", mg.scan(flat, portrait)["flags"])


if __name__ == "__main__":
    unittest.main()
