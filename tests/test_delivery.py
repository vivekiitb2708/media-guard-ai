import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import find_spec
from pathlib import Path

from mediaguard import pdf, pictures, scanner
from mediaguard.pdf import findings, generate, headline, limit, locate, stamp, when


class DeliveryTests(unittest.TestCase):
    def test_timestamp_rollover(self):
        self.assertEqual(stamp(59.999), "01:00.00")
        self.assertEqual(stamp(None), "EOF")

    def test_signed_offset(self):
        row = {"flags": ["start_gap"], "start_gap_ms": -125, "events": []}
        self.assertEqual(next(findings(row))[0], "-125 ms")

    @unittest.skipUnless(find_spec("reportlab"), "Optional PDF dependency")
    def test_pdf(self):
        report = json.loads((Path(__file__).resolve().parents[1] / "web/demo.json").read_text())
        report["files"][0]["name"] = "cut <1> & <2>.mp4"
        report["files"] *= 6
        buf = io.BytesIO()
        generate(report, "Sample & test", buf)
        self.assertTrue(buf.getvalue().startswith(b"%PDF-"))


class WordingTests(unittest.TestCase):
    def test_headline_never_overstates(self):
        self.assertEqual(headline(["pass"]), "This file is ready")
        self.assertEqual(headline(["pass", "pass"]), "All 2 files are ready")
        self.assertIn("1 file should be checked", headline(["pass", "review"]))
        self.assertEqual(headline(["fail", "error", "pass"]), "2 of 3 files must be fixed before delivery")

    def test_every_rule_reads_as_words(self):
        from mediaguard import spec
        example = spec.load(Path(__file__).resolve().parents[1] / "examples/acme-vertical.yaml")["rules"]
        self.assertEqual(set(pdf.RULE_NAMES), set(spec.RULES))
        words = {rule: limit(rule, want) for rule, want in example.items()}
        self.assertEqual(words["resolution"], "at least 1080 x 1920")
        self.assertEqual(words["duration_s"], "6 to 30 s")
        self.assertEqual(words["loudness_lufs"], "-15 to -13 LUFS")
        self.assertEqual(words["frame_rate"], "24, 25 or 30 fps")
        self.assertEqual(words["true_peak_dbtp"], "at most -1 dBTP")
        self.assertEqual(limit("resolution", {"any": [[1080, 1920], [1080, 1080]]}), "1080 x 1920 or 1080 x 1080")

    def test_times(self):
        self.assertEqual(when({"start": None, "end": None}), "Whole file")
        self.assertEqual(when({"start": 8, "end": 9.52}), "0:08.0 to 0:09.5")
        self.assertEqual(when({"start": 59.96, "end": None, "approximate": True}), "About 1:00.0 to the end")

    def test_frames_stay_inside_the_file(self):
        self.assertEqual(pictures.moments(3, 4, 12), [2.75, 3.5, 4.25])
        self.assertEqual(pictures.moments(0, 1, 12), [.5, 1.25])
        self.assertEqual(pictures.moments(10, None, 12), [9.75, 11])


@unittest.skipUnless(find_spec("reportlab"), "Optional PDF dependency")
class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name)
        cls.clip = cls.folder / "in" / "cut.mp4"
        cls.clip.parent.mkdir()
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=180x320:r=25:d=4", "-f", "lavfi",
                        "-i", "sine=1000:d=4:r=48000", "-vf", "drawbox=t=fill:c=black:enable='between(t,1,2)'",
                        "-af", "volume=0:enable='between(t,2,3)':eval=frame", "-c:v", "mpeg4", "-c:a", "aac",
                        str(cls.clip)], check=True)
        cls.spec = cls.folder / "s.yaml"
        cls.spec.write_text("mediaguard_spec: 1\nname: Test\nrules: {duration_s: {max: 3}}\n")

    def test_pictures_show_the_fault(self):
        before, during, after = pictures.frames(self.clip, 1, 2, 4)
        self.assertEqual([x[2] for x in (before, during, after)], [False, True, False])
        self.assertTrue(during[1].getvalue().startswith(b"\xff\xd8"))
        self.assertLess(len(during[1].getvalue()), len(before[1].getvalue()) / 3)  # Black compresses to little.
        levels = pictures.waveform(self.clip, 40)
        self.assertLess(max(levels[22:28]), .01)
        self.assertGreater(min(levels[2:18]), .05)

    def test_unreadable_media_gives_no_picture(self):
        bad = self.folder / "bad.mp4"
        bad.write_bytes(b"x")
        self.assertEqual((pictures.frames(bad, 1, 2, 4), pictures.waveform(bad)), ([], []))

    def test_check_writes_an_illustrated_pdf(self):
        out = self.folder / "r.pdf"
        with redirect_stdout(io.StringIO()):
            code = scanner.main(["check", str(self.clip.parent), "--spec", str(self.spec), "--pdf", str(out),
                                 "--client", "A & B <Ltd>"])
        self.assertEqual(code, 1)
        self.assertGreaterEqual(out.read_bytes().count(b"/Subtype /Image"), 3)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            scanner.main(["check", str(self.clip.parent), "--spec", str(self.spec), "--pdf", str(out)])

    def test_media_folder_is_optional_and_ambiguous_names_get_no_picture(self):
        self.assertEqual(locate(["cut.mp4"], self.folder), {"cut.mp4": self.clip})
        (self.folder / "two").mkdir(exist_ok=True)
        copy = self.folder / "two" / "cut.mp4"
        copy.write_bytes(b"x")
        self.addCleanup(copy.unlink)
        self.assertEqual(locate(["cut.mp4"], self.folder), {})
        self.assertEqual(locate(["in/cut.mp4"], self.folder), {"in/cut.mp4": self.clip})

    def test_waivers_errors_and_landscape(self):
        report = scanner.batch([self.clip, self.folder / "gone.mp4"], {"min_width": 1920, "min_height": 1080})
        report["files"][0]["findings"][0]["waived"] = {"reason": "Agreed", "approved_by": "Priya"}
        report["files"][0]["video"].update(display_width=320, display_height=180)
        buf = io.BytesIO()
        generate(report, "T", buf, media={"cut.mp4": self.clip})
        self.assertTrue(buf.getvalue().startswith(b"%PDF-"))


if __name__ == "__main__":
    unittest.main()
