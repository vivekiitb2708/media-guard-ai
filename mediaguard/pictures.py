"""Draw evidence for a finding from the media itself: frames for picture, a waveform for sound."""
import subprocess
from io import BytesIO
from pathlib import Path

import numpy as np

SOUND = {"silence", "clip_risk", "stereo_imbalance", "loudness_lufs", "true_peak_dbtp", "audio_channels",
         "sample_rate_hz", "audio_codec", "missing_audio", "start_gap"}
NONE = {"scan_error", "missing_video", "filename", "unknown_start", "unknown_bitrate"}
FRAME_HEIGHT = 360


def run(args):
    try:
        done = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", *args], capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return b""
    return done.stdout


def frame(path, at):
    """One upright JPEG frame at the shape a viewer sees, or None."""
    data = run(["-ss", f"{max(at, 0):.3f}", "-protocol_whitelist", "file", "-i", str(Path(path).resolve()),
                "-frames:v", "1", "-vf", f"scale=w='max(2,trunc({FRAME_HEIGHT}*dar/2)*2)':h={FRAME_HEIGHT},setsar=1",
                "-f", "image2pipe", "-c:v", "mjpeg", "-q:v", "4", "-"])
    return data or None


def moments(start, end, duration):
    """Before, during and after a fault, or the middle of the file."""
    if start is None:
        return [duration / 2]
    end = duration if end is None else end
    middle = (start + end) / 2
    return [t for t in (start - .25, middle, end + .25) if t == middle or 0 <= t <= duration - .1]


def frames(path, start, end, duration):
    """Return (time, JPEG, during the fault) for each picture that could be read."""
    found = []
    for at in moments(start, end, duration):
        data = frame(path, at)
        if data:
            during = start is None or start <= at <= (duration if end is None else end)
            found.append((at, BytesIO(data), during))
    return found


def waveform(path, points=240):
    """Loudest level in each slice of the whole file, from 0 to 1, or an empty list."""
    data = run(["-protocol_whitelist", "file", "-i", str(Path(path).resolve()), "-map", "0:a:0", "-ac", "1",
                "-ar", "8000", "-f", "f32le", "-"])
    samples = np.abs(np.frombuffer(data[:len(data) - len(data) % 4], "<f4"))
    if not len(samples):
        return []
    edges = np.linspace(0, len(samples), points + 1).astype(int)
    return [float(min(samples[a:max(b, a + 1)].max(), 1)) if a < len(samples) else 0.
            for a, b in zip(edges, edges[1:])]
