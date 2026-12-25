"""Findings must locate planted faults and explain them once."""
import json
import subprocess
import tempfile
import unittest
from importlib.util import find_spec
from io import BytesIO
from pathlib import Path

from mediaguard import pdf as delivery
from mediaguard import scanner as mg
from mediaguard import findings as mf
from mediaguard import video as mv
import samples
import video_fixture as fixture


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", *map(str, args)], check=True)


def by_rule(row):
    out = {}
    for x in row["findings"]:
        out.setdefault(x["rule"], []).append(x)
    return out


class FindingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name)
        samples.build(cls.folder)
        cls.reel = cls.folder / "reel.mkv"
        fixture.build(cls.reel)

    def test_planted_spatial_faults_are_timed(self):
        found = by_rule(mg.scan(self.reel))
        for rule, start, end in (("blur", 2, 4), ("noise", 4, 6), ("blocking", 6, 8)):
            row, = found[rule]
            # Matroska rounds timestamps to milliseconds. One frame lasts 83 ms.
            self.assertAlmostEqual(row["start"], start, delta=.09)
            self.assertAlmostEqual(row["end"], end, delta=.09)
            self.assertEqual(row["severity"], "review")
            self.assertTrue(row["measured"] and row["expected"] and row["fix"])

    def test_a_long_hold_is_reported_once_as_a_freeze(self):
        row = mg.scan(self.reel)
        self.assertIn("duplicates", row["flags"])
        found = by_rule(row)
        self.assertEqual(len(found["freeze"]), 1)
        self.assertNotIn("duplicates", found)

    def test_a_short_stutter_is_still_reported(self):
        # Five repeats at 12 fps last under the 0.75 s freeze threshold.
        path = self.folder / "stutter.mkv"
        ffmpeg("-f", "lavfi", "-i", "testsrc2=s=320x180:r=12:d=4", "-f", "lavfi", "-i", "sine=d=4",
               "-vf", "loop=loop=5:size=1:start=24,trim=end=4", "-c:v", "ffv1", path)
        row, = by_rule(mg.scan(path))["duplicates"]
        self.assertAlmostEqual(row["start"], 2, delta=.09)
        self.assertAlmostEqual(row["end"], 2.5, delta=.09)
        self.assertEqual(row["measured"], "5 repeats")

    def test_late_video_shifts_the_times(self):
        path = self.folder / "late.mkv"
        ffmpeg("-i", self.reel, "-itsoffset", "1", "-i", self.reel,
               "-map", "1:v", "-map", "0:a", "-c", "copy", path)
        row, = by_rule(mg.scan(path))["blur"]
        self.assertAlmostEqual(row["start"], 3, delta=.09)

    def test_clipping_names_the_channel_and_time(self):
        row, = by_rule(mg.scan(self.folder / "stereo-check.wav"))["clip_risk"]
        self.assertAlmostEqual(row["start"], 1, delta=.001)
        self.assertGreaterEqual(row["end"], row["start"])
        self.assertIn("channel 1", row["measured"])

    def test_user_limits_fail_but_judgement_calls_do_not(self):
        control = self.folder / "control.mkv"
        row = mg.scan(control, {"min_width": 1280, "min_height": 720})
        self.assertEqual((row["verdict"], row["status"]), ("fail", "review"))
        self.assertEqual(row["findings"][0]["expected"], "at least 1280x720")
        self.assertEqual(mg.scan(self.folder / "hold.mkv")["verdict"], "review")
        clean = mg.scan(control)
        self.assertEqual((clean["verdict"], clean["findings"]), ("pass", []))

    def test_findings_agree_with_status(self):
        paths = [*self.folder.glob("*.mkv"), *self.folder.glob("*.wav"), self.folder / "gone.mp4"]
        for row in mg.batch(paths)["files"]:
            self.assertEqual(bool(row["findings"]), row["status"] != "pass", row["name"])
            self.assertEqual(row["verdict"], row["status"], row["name"])

    @unittest.skipUnless(find_spec("reportlab"), "Optional PDF dependency")
    def test_pdf_accepts_new_and_old_reports(self):
        report = mg.batch([self.reel, self.folder / "stereo-check.wav"], {"min_width": 1280})
        report = json.loads(json.dumps(report, allow_nan=False))
        for old in (False, True):
            if old:
                for row in report["files"]:
                    del row["findings"], row["verdict"]
            out = BytesIO()
            delivery.generate(report, "Check", out)
            self.assertTrue(out.getvalue().startswith(b"%PDF-"))


class UnitTests(unittest.TestCase):
    def test_separate_faults_stay_separate(self):
        frames = [fixture.frame(n if n < 48 else n - 48) for n in range(96)]
        metrics, _ = mv.analyze(BytesIO(b"".join(f.tobytes() for f in frames)), 320, 192, mv.DEFAULTS)
        self.assertEqual([s[:2] for s in metrics["spans"]["blur"]], [[24, 48], [72, 96]])

    def test_variable_frame_rate_is_marked(self):
        self.assertFalse(mf.clock({"avg_frame_rate": "30000/1001", "r_frame_rate": "30000/1001"})[1])
        self.assertTrue(mf.clock({"avg_frame_rate": "27/1", "r_frame_rate": "30/1"})[1])
        self.assertIsNone(mf.clock({"avg_frame_rate": "0/0", "r_frame_rate": "0/0"})[0])

    def test_long_lists_say_what_was_left_out(self):
        rows = mf.limited([mf.finding("blur", n, n + 1) for n in range(60)], "blur")
        self.assertEqual(len(rows), 51)
        self.assertEqual(rows[-1]["measured"], "10 more intervals not listed")


if __name__ == "__main__":
    unittest.main()
