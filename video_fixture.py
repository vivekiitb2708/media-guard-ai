"""Deterministic visual fault reel at 12 fps. No external source footage."""
from pathlib import Path
import subprocess

import numpy as np


def pattern(n):
    y, x = np.mgrid[:192, :320]
    u = (n % 24) * np.pi / 12
    img = 72 + .25*x + 21*np.sin(x/30 + u)
    r = np.hypot(x-120-12*np.sin(u), y-96)
    img[r < 72] = 41
    img[r < 53] = 211
    img[r < 32] = 76
    img[r < 16] = 244
    bars = (x >= 212) & (x < 292) & (y >= 36) & (y < 156)
    img[bars] = np.where((x[bars]//4)%2, 47, 227)
    return img.astype(np.uint8)


def frame(n):
    z = pattern(n if n < 96 else 96)
    rng = np.random.default_rng(n)
    if 24 <= n < 48:
        # Six separable box passes soften the same source used for the control.
        z = z.astype(float)
        for _ in range(6):
            for axis in (0, 1):
                z = sum(np.roll(z, i, axis) for i in range(-3, 4))/7
    elif 48 <= n < 72:
        z = z + rng.normal(0, 24, z.shape)
    elif 72 <= n < 96:
        offsets = rng.integers(-24, 25, (24, 40))
        z = z + offsets.repeat(8, axis=0).repeat(8, axis=1)
    return np.clip(z, 0, 255).astype(np.uint8)


def build(target):
    args = ["ffmpeg", "-nostdin", "-v", "error", "-n", "-f", "rawvideo", "-pix_fmt",
            "gray", "-s", "320x192", "-r", "12", "-i", "pipe:0", "-f", "lavfi",
            "-i", "sine=frequency=440:sample_rate=48000:duration=10", "-c:v", "ffv1",
            "-c:a", "pcm_s16le", str(target)]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as proc:
        for n in range(120):
            proc.stdin.write(frame(n).tobytes())
        proc.stdin.close()
        if proc.wait():
            raise ValueError("Could not encode the visual sample")


if __name__ == "__main__":
    Path("samples").mkdir(exist_ok=True)
    build("samples/visual-check.mkv")
