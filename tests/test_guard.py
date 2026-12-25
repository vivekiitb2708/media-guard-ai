import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import subprocess
import tempfile
import unittest
import wave

from mediaguard import scanner as mg
import samples


class ParserTests(unittest.TestCase):
    def test_legacy_prefix(self):
        log = "[Parsed_blackdetect_0 @ ptr] black_start:1 black_end:2 black_duration:1"
        self.assertEqual(mg.intervals(log, 4), [{"kind": "black", "start": 1, "end": 2}])

    def test_unknown_end(self):
        event = mg.intervals("[freezedetect @ p] lavfi.freezedetect.freeze_start: 3", None)
        self.assertIsNone(event[0]["end"])

    def test_unrelated_output(self):
        self.assertEqual(mg.intervals("title: silence_start: 2", 6), [])


class ScanTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.folder = Path(cls.temp.name)
        samples.build(cls.folder)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_control(self):
        result = mg.scan(self.folder / "control.mkv")
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["video"]["width"], 480)
        self.assertEqual(result["start_gap_ms"], 0)

    def test_black_and_silence(self):
        events = mg.scan(self.folder / "dropouts.mkv")["events"]
        self.assertEqual([x["kind"] for x in events], ["black", "silence"])
        for e, pair in zip(events, [(1, 2), (3, 4.5)]):
            for k, v in zip(("start", "end"), pair):
                self.assertAlmostEqual(e[k], v, delta=.045)

    def test_custom_thresholds(self):
        policy = {"black_s": 2, "freeze_s": 2, "silence_s": 2}
        self.assertEqual(mg.scan(self.folder / "dropouts.mkv", policy)["status"], "pass")

    def test_hold_to_eof(self):
        event, = mg.scan(self.folder / "hold.mkv")["events"]
        self.assertEqual(event["kind"], "freeze")
        self.assertAlmostEqual(event["start"], 4, delta=.045)
        self.assertEqual(event["end"], 6)

    def test_missing_audio(self):
        self.assertEqual(mg.scan(self.folder / "muted.mkv")["flags"], ["missing_audio"])

    def test_audio_only(self):
        path = self.folder / "quiet track.wav"
        with wave.open(str(path), "wb") as fp:
            fp.setparams((1, 2, 16000, 0, "NONE", "NONE"))
            fp.writeframes(bytes(32000))
        self.assertEqual(mg.scan(path)["events"][0]["kind"], "silence")

    def test_delayed_audio(self):
        path = self.folder / "late.mkv"
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(self.folder / "control.mkv"),
                        "-itsoffset", "0.2", "-i", str(self.folder / "control.mkv"),
                        "-map", "0:v", "-map", "1:a", "-c", "copy", str(path)], check=True)
        row = mg.scan(path)
        self.assertEqual(row["start_gap_ms"], 200)
        self.assertIn("start_gap", row["flags"])

    def test_invalid_input_does_not_stop_batch(self):
        bad = self.folder / "bad.mkv"
        bad.write_bytes(b"invalid input")
        out = io.StringIO()
        with redirect_stderr(io.StringIO()), redirect_stdout(out):
            self.assertEqual(mg.main([str(bad), str(self.folder / "control.mkv")]), 2)
        self.assertEqual([x["status"] for x in json.loads(out.getvalue())["files"]],
                         ["error", "pass"])

    def test_no_overwrite(self):
        path = self.folder / "existing.json"
        path.write_text("keep")
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            mg.main([str(self.folder / "control.mkv"), "-o", str(path)])
        self.assertEqual(path.read_text(), "keep")

    def test_demo_matches_report(self):
        web = Path(__file__).resolve().parents[1] / "web"
        saved = json.loads((web / "demo.json").read_text())["files"][0]
        row = mg.scan(web / "ribbon.mp4")
        self.assertEqual([e["kind"] for e in row["events"]], ["black","silence","freeze"])
        for actual, expected in zip(row["events"], saved["events"], strict=True):
            for key in ("start", "end"):
                self.assertAlmostEqual(actual[key], expected[key], delta=.08)
