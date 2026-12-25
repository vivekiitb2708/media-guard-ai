"""The fast audio measurement must agree with a simple sample-by-sample version."""
import io
import math
import random
import struct
import unittest

from mediaguard import audio as mg_audio

LIMIT, MIN_RUN = mg_audio.LIMIT, mg_audio.MIN_RUN


def reference(stream, channels, rate):
    """Keep per-channel state across reads, including partial frames."""
    if channels < 1 or rate < 1:
        raise ValueError("Invalid audio format")
    frame = struct.Struct(f"<{channels}f")
    energy = [0.0] * channels
    runs = [0] * channels
    counts = [0] * channels
    first = [None] * channels
    last = [None] * channels
    total = 0
    pending = b""
    while block := stream.read(65536):
        block = pending + block
        cut = len(block) - len(block) % frame.size
        pending = block[cut:]
        for values in frame.iter_unpack(block[:cut]):
            for i, value in enumerate(values):
                if not math.isfinite(value):
                    raise ValueError("Invalid PCM sample")
                energy[i] += value * value
                sign = 1 if value >= LIMIT else -1 if value <= -LIMIT else 0
                runs[i] = (runs[i] + sign if runs[i] * sign > 0 else sign)
                if abs(runs[i]) == MIN_RUN:
                    counts[i] += 1
                    if first[i] is None:
                        first[i] = round((total + 1 - MIN_RUN) / rate, 6)
                if abs(runs[i]) >= MIN_RUN:
                    last[i] = round((total + 1) / rate, 6)
            total += 1
    if pending or not total:
        raise ValueError("Incomplete or empty PCM")
    rms = [round(10 * math.log10(e / total), 3) if e else None for e in energy]
    delta = None
    if channels == 2 and None not in rms:
        delta = round(rms[0] - rms[1], 3)
    return {"rms_dbfs": rms, "left_minus_right_db": delta,
            "clip_runs": counts, "first_clip_s": first, "last_clip_s": last}


class Chunks(io.BytesIO):
    """Return awkward block sizes so runs and frames cross block edges."""
    def read(self, size=-1):
        return super().read(random.choice((1, 3, 4, 7, 16, 61)))


class ReferenceTests(unittest.TestCase):
    def test_matches_reference_on_random_clipping(self):
        random.seed(7)
        for case in range(300):
            channels = random.choice((1, 2, 6))
            level = random.choice((0, 1, 1, -1, .5))
            values = []
            for _ in range(random.randint(1, 60) * channels):
                if random.random() < .35:
                    level = random.choice((0, 1, -1, .9999, .99989, -.3))
                values.append(level)
            data = struct.pack(f"<{len(values)}f", *values)
            with self.subTest(case=case):
                self.assertEqual(mg_audio.measure(Chunks(data), channels, 48000),
                                 reference(io.BytesIO(data), channels, 48000))


if __name__ == "__main__":
    unittest.main()
