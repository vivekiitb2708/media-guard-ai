"""Bounded local video decoding and temporal diagnostics."""
import subprocess
import numpy as np

HZ, WIDTH, HEIGHT, LIMIT = 12, 320, 180, 180
PROFILES = {"sensitive": 6, "standard": 12, "conservative": 20}


def decode(path, count=LIMIT):
    """Decode a short local MP4. Disallow nested external media references."""
    if not 4 <= count <= LIMIT:
        raise ValueError("Invalid sample count")
    args = ["ffmpeg", "-v", "error", "-nostdin", "-xerror", "-protocol_whitelist",
            "file", "-f", "mov", "-enable_drefs", "0", "-threads", "2",
            "-i", str(path), "-map", "0:V:0", "-an", "-sn", "-dn",
            "-vf", f"fps={HZ},scale={WIDTH}:{HEIGHT}:flags=bilinear,format=gray",
            "-frames:v", str(count), "-threads", "1", "-f", "rawvideo", "pipe:1"]
    raw = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                         timeout=30, check=True).stdout
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, HEIGHT, WIDTH)
    if len(frames) < 4:
        raise ValueError("Too few samples")
    return frames


def analyze(frames, profile="standard"):
    """Transition i ends at sample i. Index zero is never scored."""
    if frames.ndim != 3 or len(frames) < 4 or frames.dtype != np.uint8:
        raise ValueError("Expected at least four uint8 grayscale frames")
    pixels = frames.reshape(len(frames), -1)
    changes = np.diff(pixels.sum(axis=1, dtype=np.int64)) / pixels.shape[1]
    repeats = (np.flatnonzero((pixels[1:] == pixels[:-1]).all(axis=1)) + 1).tolist()
    flicker = set()
    run, previous = 0, 0
    for i, delta in enumerate(changes, 1):
        if abs(delta) < PROFILES[profile]:
            run = 0
        elif delta * previous < 0:
            run += 1
        else:
            run = 1
        if run >= 3:
            flicker.update(range(i-2, i+1))
        previous = delta
    return {"profile": profile, "jump": PROFILES[profile], "hz": HZ,
            "samples": len(frames), "repeats": repeats, "flicker": sorted(flicker),
            "consistency": round(100*(1-len(flicker.union(repeats))/len(changes)), 1),
            "meanLumaChanges": changes.round(2).tolist()}
