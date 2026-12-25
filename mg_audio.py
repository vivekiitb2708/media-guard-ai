"""Streaming sample checks and FFmpeg EBU R128 summary parsing."""
import math
import re
import struct
import subprocess
import tempfile
import threading

LIMIT = 0.9999
MIN_RUN = 3


def measure(stream, channels, rate):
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


def summary(log):
    section = log.rsplit("Summary:", 1)[-1]
    def read(label, unit):
        m = re.search(r"(?m)^\s*" + label + r":\s*(-?inf|[-+\d.]+)\s+" + unit, section)
        if not m:
            raise ValueError("Missing FFmpeg loudness summary")
        x = float(m[1])
        return x if math.isfinite(x) else None
    integrated = read("I", "LUFS")
    return {"integrated_lufs": integrated if integrated is not None and integrated > -70 else None,
            "true_peak_dbtp": read("Peak", "dBFS")}


def flags(metrics, limit):
    result = []
    if any(metrics["clip_runs"]):
        result.append("clip_risk")
    levels = metrics["rms_dbfs"]
    delta = metrics["left_minus_right_db"]
    if len(levels) == 2 and (levels.count(None) == 1 or
                             (delta is not None and abs(delta) > limit)):
        result.append("stereo_imbalance")
    return result


def decode(cmd, audio):
    # Second output of the same FFmpeg process carries unfiltered PCM.
    args = [*cmd, "-map", f"0:{audio['index']}", "-c:a", "pcm_f32le", "-f", "f32le", "pipe:1"]
    with tempfile.TemporaryFile() as err, subprocess.Popen(
            args, stdout=subprocess.PIPE, stderr=err) as proc:
        timer = threading.Timer(600, proc.kill)
        timer.start()
        try:
            metrics = measure(proc.stdout, int(audio["channels"]), int(audio["sample_rate"]))
            if proc.wait():
                raise ValueError("Audio decode failed or timed out")
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
        err.seek(0)
        log = err.read().decode("utf-8", "replace")
    metrics.update(summary(log))
    return log, metrics
