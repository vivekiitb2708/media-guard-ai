"""Bounded local video decoding and temporal diagnostics."""
import subprocess
import numpy as np

HZ, WIDTH, HEIGHT, LIMIT = 12, 320, 180, 180
PROFILES = {"sensitive": 6, "standard": 12, "conservative": 20}


def decode(path, count=LIMIT, *, native=False):
    """Decode a short local MP4; optionally avoid fps-filter duplicates.

    Native mode examines at most 180 source frames within the first 15 seconds.
    Indices are ordinal, not timestamps (especially for variable frame rate).
    """
    if not 4 <= count <= LIMIT:
        raise ValueError("Invalid sample count")
    filters = f"scale={WIDTH}:{HEIGHT}:flags=bilinear,format=gray"
    if not native:
        filters = f"fps={HZ}," + filters
    args = ["ffmpeg", "-v", "error", "-nostdin", "-xerror", "-protocol_whitelist",
            "file", "-f", "mov", "-enable_drefs", "0", "-threads", "2",
            "-i", str(path), "-map", "0:V:0", "-an", "-sn", "-dn",
            "-vf", filters, "-fps_mode", "passthrough",
            *(["-t", "15"] if native else []),
            "-frames:v", str(count), "-threads", "1", "-f", "rawvideo", "pipe:1"]
    raw = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                         timeout=30, check=True).stdout
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, HEIGHT, WIDTH)
    if len(frames) < 4:
        raise ValueError("Too few samples")
    return frames


def analyze(frames, profile="standard", *, hz=HZ):
    """Transition i ends at sample i. Index zero is never scored."""
    if frames.ndim != 3 or len(frames) < 4 or frames.dtype != np.uint8:
        raise ValueError("Expected at least four uint8 grayscale frames")
    pixels = frames.reshape(len(frames), -1)
    changes = np.diff(pixels.sum(axis=1, dtype=np.int64)) / pixels.shape[1]
    repeats = (np.flatnonzero((pixels[1:] == pixels[:-1]).all(axis=1)) + 1).tolist()
    # Keep approximate matches separate so archived exact-match scores stay stable.
    near = []
    for i in range(1, len(pixels)):
        diff = np.abs(pixels[i].astype(np.int16) - pixels[i-1])
        if 0 < diff.sum() <= 0.25 * diff.size and diff.max() <= 3:
            near.append(i)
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
    return {"profile": profile, "jump": PROFILES[profile], "hz": hz,
            "samples": len(frames), "repeats": repeats, "nearRepeats": near, "flicker": sorted(flicker),
            "consistency": round(100*(1-len(flicker.union(repeats))/len(changes)), 1),
            "meanLumaChanges": changes.round(2).tolist()}
