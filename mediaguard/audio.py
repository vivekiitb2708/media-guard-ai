"""Streaming sample checks and FFmpeg EBU R128 summary parsing."""
import math
import re
import subprocess
import tempfile
import threading

import numpy as np

LIMIT = 0.9999
MIN_RUN = 3


def runs_in(signs):
    """Split a sign array into (start, length, sign) runs."""
    edges = np.flatnonzero(np.diff(signs)) + 1
    starts = np.concatenate(([0], edges))
    lengths = np.diff(np.concatenate((starts, [len(signs)])))
    return zip(starts.tolist(), lengths.tolist(), signs[starts].tolist())


def measure(stream, channels, rate):
    """Keep per-channel state across reads, including partial frames."""
    if channels < 1 or rate < 1:
        raise ValueError("Invalid audio format")
    size = 4 * channels
    energy = np.zeros(channels)
    carry = [0] * channels  # Signed length of a run reaching the end of the last block.
    counts = [0] * channels
    first = [None] * channels
    last = [None] * channels
    total = 0
    pending = b""
    while block := stream.read(1 << 20):
        block = pending + block
        cut = len(block) - len(block) % size
        pending = block[cut:]
        if not cut:
            continue
        values = np.frombuffer(block[:cut], "<f4").reshape(-1, channels).astype(np.float64)
        if not np.isfinite(values).all():
            raise ValueError("Invalid PCM sample")
        energy += np.einsum("ij,ij->j", values, values)
        signs = (values >= LIMIT).astype(np.int8) - (values <= -LIMIT).astype(np.int8)
        for i in range(channels):
            column = signs[:, i]
            if not column.any():
                carry[i] = 0
                continue
            for start, length, sign in runs_in(column):
                before = abs(carry[i]) if start == 0 and carry[i] * sign > 0 else 0
                run = before + length if sign else 0
                if run >= MIN_RUN:
                    if before < MIN_RUN:
                        counts[i] += 1
                        if first[i] is None:
                            first[i] = round((total + start - before) / rate, 6)
                    last[i] = round((total + start + length) / rate, 6)
                carry[i] = run * sign
        total += len(values)
    if pending or not total:
        raise ValueError("Incomplete or empty PCM")
    rms = [round(10 * math.log10(e / total), 3) if e else None for e in energy.tolist()]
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


def decode(source, audio, policy):
    # The first output feeds the filters. The second carries unfiltered PCM.
    args = ["ffmpeg", "-nostdin", "-nostats", "-hide_banner", "-xerror", *source,
            "-map", f"0:{audio['index']}", "-af",
            f"silencedetect=n={policy['quiet_db']}dB:d={policy['silence_s']},ebur128=peak=true:framelog=verbose",
            "-f", "null", "-", "-map", f"0:{audio['index']}", "-c:a", "pcm_f32le", "-f", "f32le", "pipe:1"]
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
