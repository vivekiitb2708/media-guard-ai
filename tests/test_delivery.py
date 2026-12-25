import io
import json
import unittest
from importlib.util import find_spec
from pathlib import Path

from mediaguard.pdf import findings, generate, stamp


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
