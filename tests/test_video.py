import io
from pathlib import Path
import tempfile
import unittest

import numpy as np

from mediaguard import scanner as mediaguard
from mediaguard import video as mv
import video_fixture as fixture


class VideoTests(unittest.TestCase):
    def test_reel(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"reel.mkv"
            fixture.build(path)
            row = mediaguard.scan(path, {"min_width": 400, "max_kbps": 1000})
            m = row["video_metrics"]
            self.assertEqual(m["first_frame"], dict(blur=24, noise=48, blocking=72, duplicates=97))
            self.assertEqual(m["longest_run"], 23)
            self.assertEqual(m["hits"], dict(blur=2, noise=2, blocking=2))
            self.assertEqual(set(row["flags"]), {"blur","noise","blocking","duplicates",
                                                 "resolution","bitrate"})

    def test_control_pattern(self):
        data = b"".join(fixture.pattern(n).tobytes() for n in range(24))
        m, flags = mv.analyze(io.BytesIO(data), 320, 192, mv.DEFAULTS)
        self.assertEqual(flags, [])
        self.assertEqual(m["usable"], 2)

    def test_skip_black(self):
        m, flags = mv.analyze(io.BytesIO(bytes(64*64*24)), 64, 64, mv.DEFAULTS)
        self.assertEqual(m["usable"], 0)
        self.assertEqual(flags, [])
        self.assertIsNone(m["worst"]["blur"])

    def test_repeat_boundary(self):
        for count in (2,3):
            data = fixture.pattern(0).tobytes()*(count+1)
            m, flags = mv.analyze(io.BytesIO(data), 320, 192, mv.DEFAULTS)
            self.assertEqual("duplicates" in flags, count == 3)
            self.assertEqual(m["repeats"], count)

    def test_one_hit_is_insufficient(self):
        data = b"".join(fixture.frame(n).tobytes() for n in range(24,36))
        m, flags = mv.analyze(io.BytesIO(data), 320, 192, mv.DEFAULTS)
        self.assertEqual(m["hits"]["blur"], 1)
        self.assertNotIn("blur", flags)

    def test_delivery_limits(self):
        p = dict(mv.DEFAULTS, min_height=720, min_width=1280, min_kbps=500, max_kbps=1000)
        frame = dict(width=1280, height=720)
        for rate in ("500000","1000000"):
            self.assertEqual(mv.delivery_flags(frame,rate,p), [])
        self.assertEqual(mv.delivery_flags(frame,None,p), ["unknown_bitrate"])
        self.assertEqual(mv.delivery_flags(frame,"499999",p), ["bitrate"])
        self.assertEqual(mv.delivery_flags(dict(frame,height=719),"500000",p), ["resolution"])

    def test_invalid_policy(self):
        for change in (dict(min_width=-1),dict(repeat_run=0),dict(min_kbps=10,max_kbps=1)):
            with self.assertRaises(ValueError):
                mv.validate(dict(mv.DEFAULTS, **change))

    def test_incomplete_frame(self):
        with self.assertRaises(ValueError):
            mv.analyze(io.BytesIO(b"bad"),64,64,mv.DEFAULTS)

    def test_small_image(self):
        self.assertIsNone(mv.scores(np.ones((12,16), np.uint8)))
