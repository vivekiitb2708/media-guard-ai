import unittest
from pathlib import Path
from unittest.mock import patch
import subprocess
import numpy as np

from mediaguard.temporal import analyze

try:
    from fastapi.testclient import TestClient
    from mediaguard import api as mg_api
except ImportError:
    TestClient = None


class TemporalTests(unittest.TestCase):
    def test_threshold_and_repeat(self):
        x = np.array([80,92,80,92,92,100], dtype=np.uint8).reshape(-1,1,1)
        self.assertEqual(analyze(x)["flicker"], [1,2,3])
        self.assertEqual(analyze(x)["repeats"], [4])
        self.assertEqual(analyze(x)["consistency"], 20)
        self.assertEqual(analyze(x,"conservative")["flicker"], [])

    def test_isolated_flash(self):
        x = np.array([80,255,80,90], dtype=np.uint8).reshape(-1,1,1)
        self.assertEqual(analyze(x)["flicker"], [])


@unittest.skipUnless(TestClient, "Install .[api] for HTTP tests")
class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(mg_api.app, base_url="http://127.0.0.1")

    def post(self, data, profile="standard", cadence="sampled"):
        return self.client.post("/v1/temporal",params={"profile":profile, "cadence":cadence},
                                headers={"content-type":"video/mp4"},content=data)

    def test_video(self):
        self.assertEqual(self.client.get("/health").status_code,200)
        result = self.post((Path(__file__).resolve().parents[1]/"web/ribbon.mp4").read_bytes())
        self.assertEqual(result.status_code,200)
        self.assertEqual(result.json()["samples"],96)
        self.assertTrue(result.json()["repeats"])

    def test_native_cadence(self):
        result = self.post((Path(__file__).resolve().parents[1]/"web/ribbon.mp4").read_bytes(),
                           cadence="native")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["cadence"], "native")
        self.assertIsNone(result.json()["hz"])
        self.assertEqual(self.post(b"movie", cadence="invalid").status_code, 422)

    def test_rejections(self):
        self.assertEqual(self.client.post("/v1/temporal",json={}).status_code,415)
        for body in (b"",b"bad"):
            self.assertEqual(self.post(body).status_code,422)
        self.assertEqual(self.post(b"x","invalid").status_code,422)
        with patch.object(mg_api,"MAX_BYTES",2):
            self.assertEqual(self.post(b"abc").status_code,413)

    def test_timeout_cleans_up(self):
        with patch.object(mg_api,"decode",side_effect=subprocess.TimeoutExpired("ffmpeg",30)) as dec:
            self.assertEqual(self.post(b"movie").status_code,504)
            self.assertFalse(dec.call_args.args[0].exists())
