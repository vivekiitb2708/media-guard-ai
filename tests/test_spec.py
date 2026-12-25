"""A spec must reject mistakes, and each rule needs a file that fails and a near miss that passes."""
import copy
import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import find_spec
from io import BytesIO
from pathlib import Path

from mediaguard import pdf as delivery
from mediaguard import scanner as mg
from mediaguard import spec as ms

HEAD = "mediaguard_spec: 1\nname: Test\n"
ROW = {"name": "ACME_diwali_v3_9x16.mp4", "duration": 15.0, "bit_rate": "6000000", "container": "mp4",
       "size_bytes": 20_000_000, "status": "pass", "verdict": "pass", "flags": [], "events": [], "findings": [],
       "video": {"codec_name": "h264", "display_width": 1080, "display_height": 1920,
                 "display_aspect": .5625, "avg_frame_rate": "30000/1001"},
       "audio": {"codec_name": "aac", "channels": 2, "sample_rate": "48000"},
       "audio_metrics": {"integrated_lufs": -14.0, "true_peak_dbtp": -1.0}}


def spec(rules, extra=""):
    return ms.parse(HEAD + "rules:\n  " + rules + "\n" + extra)


def judge(rules, extra="", **change):
    row = copy.deepcopy(ROW)
    for key, value in change.items():
        if isinstance(value, dict) and isinstance(row[key], dict):
            row[key].update(value)
        else:
            row[key] = value
    return ms.judge(row, spec(rules, extra))


class SpecFileTests(unittest.TestCase):
    def problem(self, text):
        with self.assertRaises(ms.SpecError) as caught:
            ms.parse(text)
        return str(caught.exception)

    def test_example_is_valid_and_covers_every_rule(self):
        path = Path(__file__).resolve().parents[1] / "examples/acme-vertical.yaml"
        loaded = ms.load(path)
        self.assertEqual(set(loaded["rules"]), set(ms.RULES))
        self.assertEqual(loaded["off"], ["blur"])

    def test_typo_is_an_error_with_a_suggestion(self):
        self.assertIn("Did you mean 'loudness_lufs'", self.problem(HEAD + "rules: {loudness_luf: {target: -14, tolerance: 1}}"))
        self.assertIn("Did you mean 'review'", self.problem(HEAD + "rules: {frame_rate: 25}\nreveiw: {blur: off}"))

    def test_every_problem_is_listed_at_once(self):
        message = self.problem(HEAD + "rules: {duration_s: {min: 9, max: 3}, container: [mp5]}")
        self.assertIn("min is above max", message)
        self.assertIn("mp5", message)

    def test_unquoted_ratio_is_explained(self):
        # YAML reads 9:16 without quotes as the number 556.
        self.assertIn("in quotes", self.problem(HEAD + "rules: {aspect_ratio: 9:16}"))

    def test_bad_specs(self):
        for text in ("", "- a", "rules: {", HEAD, HEAD + "rules: {}", HEAD + "rules: [a]", "name: x\nrules: {frame_rate: 25}",
                     "mediaguard_spec: 2\nname: x\nrules: {frame_rate: 25}",
                     HEAD + "rules: {frame_rate: 25, frame_rate: 30}", HEAD + "rules: {frame_rate: yes}",
                     HEAD + "rules: {frame_rate: .nan}", HEAD + "rules: {resolution: 1080}",
                     HEAD + "rules: {loudness_lufs: -14}", HEAD + "rules: {filename: 'a/{b}'}",
                     HEAD + "rules: {frame_rate: 25}\nreview: {freeze_s: 0}",
                     HEAD + "rules: {frame_rate: 25}\nwaivers: [{file: a.mp4, rule: frame_rate}]",
                     HEAD + "rules: {frame_rate: 25}\nwaivers: [{file: a, rule: b, reason: c, approved_by: d}]",
                     HEAD + "rules: {frame_rate: !!python/object/apply:os.getcwd []}"):
            with self.subTest(text=text):
                self.problem(text)


class RuleTests(unittest.TestCase):
    def test_each_rule_has_a_pass_and_a_fail(self):
        cases = [
            ("container: [mp4]", {}, {"container": "mov"}),
            ("video_codec: h264", {}, {"video": {"codec_name": "hevc"}}),
            ("audio_codec: [aac]", {}, {"audio": {"codec_name": "mp3"}}),
            ("resolution: {min: 1080x1920}", {}, {"video": {"display_width": 1079}}),
            ("resolution: {max: 1080x1920}", {}, {"video": {"display_height": 1921}}),
            ("resolution: [1080x1920, 1080x1080]", {}, {"video": {"display_height": 1919}}),
            ('aspect_ratio: "9:16"', {"video": {"display_aspect": 720 / 1278}}, {"video": {"display_aspect": .8}}),
            ("frame_rate: [29.97]", {}, {"video": {"avg_frame_rate": "30/1"}}),
            ("frame_rate: [23.976]", {"video": {"avg_frame_rate": "24000/1001"}}, {"video": {"avg_frame_rate": "24/1"}}),
            ("duration_s: {min: 6, max: 15}", {}, {"duration": 15.04}),
            ("bitrate_kbps: {min: 6000}", {}, {"bit_rate": "5999000"}),
            ("file_size_mb: {max: 20}", {}, {"size_bytes": 20_000_001}),
            ("audio_channels: [2]", {}, {"audio": {"channels": 1}}),
            ("sample_rate_hz: [48000]", {}, {"audio": {"sample_rate": "44100"}}),
            ("loudness_lufs: {target: -13, tolerance: 1}", {}, {"audio_metrics": {"integrated_lufs": -14.1}}),
            ("loudness_lufs: {target: -13, tolerance: 1}", {}, {"audio_metrics": {"integrated_lufs": None}}),
            ("true_peak_dbtp: {max: -1}", {}, {"audio_metrics": {"true_peak_dbtp": -.9}}),
            ("true_peak_dbtp: {max: -1}", {"audio_metrics": {"true_peak_dbtp": None}}, {"audio_metrics": {"true_peak_dbtp": 0}}),
            ('filename: "ACME_{campaign}_{version}_9x16"', {}, {"name": "ACME_diwali_9x16.mp4"}),
            ('filename: "ACME_{campaign}_{version}_9x16"', {"name": "x/ACME_Été-24_v1_9x16.mov"}, {"name": "acme_a_v1_9x16.mp4"}),
        ]
        self.assertEqual({c[0].split(":")[0] for c in cases}, set(ms.RULES))
        for rules, good, bad in cases:
            with self.subTest(rules=rules):
                self.assertEqual(judge(rules, **good)["verdict"], "pass")
                row = judge(rules, **bad)
                self.assertEqual((row["verdict"], row["status"]), ("fail", "review"))
                x, = row["findings"]
                self.assertTrue(x["measured"] and x["expected"] and x["fix"])

    def test_phone_video_drifting_around_30_fps(self):
        # Averages read from real phone clips in shotstack/test-media.
        for average in ("7402500/246649", "32670000/1089859", "3993750/133049"):
            drifting = {"avg_frame_rate": average, "nominal_frame_rate": "30/1"}
            self.assertEqual(judge("frame_rate: 30", video=drifting)["verdict"], "pass")
            self.assertEqual(judge("frame_rate: 29.97", video=drifting)["verdict"], "fail")
        uneven = {"avg_frame_rate": "27/1", "nominal_frame_rate": "30/1"}
        row = judge("frame_rate: 30", video=uneven)
        self.assertEqual(row["findings"][0]["measured"], "27 fps average, variable")

    def test_unmeasurable_is_a_review_not_a_pass(self):
        self.assertEqual(judge("bitrate_kbps: {min: 1}", bit_rate=None)["verdict"], "review")

    def test_missing_audio_fails_once(self):
        row = judge("loudness_lufs: {target: -14, tolerance: 1}\n  audio_channels: [2]", audio=None, audio_metrics=None)
        self.assertEqual([x["rule"] for x in row["findings"]], ["missing_audio"])
        self.assertEqual(row["verdict"], "fail")

    def test_waiver_covers_only_its_own_file_and_rule(self):
        waiver = "waivers: [{file: ACME_diwali_v3_9x16.mp4, rule: duration_s, reason: Agreed, approved_by: Priya}]"
        row = judge("duration_s: {max: 10}", waiver)
        self.assertEqual(row["verdict"], "pass")
        self.assertEqual(row["findings"][0]["waived"], {"reason": "Agreed", "approved_by": "Priya"})
        self.assertEqual(judge("duration_s: {max: 10}", waiver, name="other.mp4")["verdict"], "fail")
        self.assertEqual(judge("duration_s: {max: 10}\n  container: [mov]", waiver)["verdict"], "fail")
        loaded = spec("duration_s: {max: 99}", waiver)
        self.assertEqual(ms.describe(loaded, [ROW])["unused_waivers"],
                         [{"file": "ACME_diwali_v3_9x16.mp4", "rule": "duration_s"}])


class CheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.folder = Path(temp.name)
        for name, gain in (("AD_loud_v1", "9dB"), ("AD_quiet_v1", "-26dB")):
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=180x320:r=25:d=2",
                            "-f", "lavfi", "-i", "sine=1000:d=2:r=48000", "-af", f"volume={gain}", "-c:v", "mpeg4",
                            "-c:a", "aac", str(cls.folder / f"{name}.mp4")], check=True)
        cls.spec = cls.folder / "ads.yaml"
        cls.spec.write_text(HEAD + 'rules:\n  container: [mp4]\n  aspect_ratio: "9:16"\n  frame_rate: 25\n'
                            '  loudness_lufs: {target: -13, tolerance: 2}\n  filename: "AD_{name}_{version}"\n')

    def run_check(self, *args):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            code = mg.main(["check", *map(str, args)])
        return code, out.getvalue()

    def test_near_silent_ad_fails_and_normal_one_passes(self):
        target = self.folder / "report.json"
        code, out = self.run_check(self.folder, "--spec", self.spec, "-o", target)
        self.assertEqual(code, 1, out)
        report = json.loads(target.read_text())
        self.assertEqual({r["name"]: r["verdict"] for r in report["files"]},
                         {"AD_loud_v1.mp4": "pass", "AD_quiet_v1.mp4": "fail"})
        quiet = next(r for r in report["files"] if "quiet" in r["name"])
        self.assertEqual([x["rule"] for x in quiet["findings"]], ["loudness_lufs"])
        self.assertIn("Not in this spec, so not checked", out)
        self.assertIn("duration_s", report["spec"]["not_checked"])
        if find_spec("reportlab"):
            pdf = BytesIO()
            delivery.generate(report, "Check", pdf)
            self.assertTrue(pdf.getvalue().startswith(b"%PDF-"))

    def test_exit_codes(self):
        good = self.folder / "AD_loud_v1.mp4"
        self.assertEqual(self.run_check(good, "--spec", self.spec)[0], 0)
        self.assertEqual(self.run_check(good, self.folder / "gone.mp4", "--spec", self.spec)[0], 2)
        still = self.folder / "still.yaml"
        still.write_text(HEAD + "rules: {container: mp4}\nreview: {silence_s: 1}\n")
        quiet = self.folder / "sub" / "hush.mp4"
        quiet.parent.mkdir()
        self.addCleanup(quiet.unlink)
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(good), "-af", "volume=0", "-c:v", "copy", str(quiet)], check=True)
        self.assertEqual(self.run_check(quiet, "--spec", still)[0], 3)
        still.write_text(HEAD + "rules: {container: mp4}\nreview: {silence_s: off}\n")
        self.assertEqual(self.run_check(quiet, "--spec", still)[0], 0)

    def test_bad_spec_stops_before_scanning(self):
        bad = self.folder / "bad.yaml"
        bad.write_text(HEAD + "rules: {codec: h264}")
        with redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as caught:
            mg.main(["check", str(self.folder), "--spec", str(bad)])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("rules.codec", err.getvalue())

    def test_container_is_read_from_the_file_not_the_extension(self):
        fake = self.folder / "fake" / "AD_x_v1.mp4"
        fake.parent.mkdir()
        self.addCleanup(fake.unlink)
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(self.folder / "AD_loud_v1.mp4"), "-c", "copy",
                        "-f", "mov", str(fake)], check=True)
        self.assertEqual(mg.scan(fake)["container"], "mov")


if __name__ == "__main__":
    unittest.main()
