"""Native-resolution luma diagnostics. No reference video is required."""
import subprocess
import tempfile
import threading

import numpy as np


DEFAULTS = {"min_width": 0, "min_height": 0, "min_kbps": 0,
            "max_kbps": 0, "blur_floor": 20, "noise_limit": 12,
            "block_limit": 6, "repeat_run": 3}
STRIDE = 12


def validate(p):
    for key in DEFAULTS:
        if type(p[key]) is not int or p[key] < 0:
            raise ValueError(f"Expected a nonnegative integer for {key}")
    if p["max_kbps"] and p["min_kbps"] > p["max_kbps"]:
        raise ValueError("Minimum bitrate is above maximum")
    if not p["repeat_run"]:
        raise ValueError("Repeat run must be at least 1")


def delivery_flags(video, bitrate, p):
    issues = []
    if video["width"] < p["min_width"] or video["height"] < p["min_height"]:
        issues.append("resolution")
    if p["min_kbps"] or p["max_kbps"]:
        if bitrate in (None, "N/A", "0"):
            issues.append("unknown_bitrate")
        else:
            kbps = int(bitrate) / 1000
            if kbps < p["min_kbps"] or (p["max_kbps"] and kbps > p["max_kbps"]):
                issues.append("bitrate")
    return issues


def grid_step(image):
    # Compare differences at codec-like 8-pixel boundaries with other steps.
    steps = np.abs(np.diff(image, axis=1)).mean(axis=0)
    boundary = (np.arange(1, image.shape[1]) % 8) == 0
    return float(np.median(steps[boundary]) - np.median(steps[~boundary]))


def scores(frame):
    h, w = frame.shape
    if min(h, w) < 32:
        return None
    # Align crop origin to the source grid. Never resize before scoring.
    y, x = max(0, (h-360)//16)*8, max(0, (w-640)//16)*8
    z = frame[y:y+360, x:x+640].astype(np.float32)
    if np.std(z) < 8:
        return None
    lap = z[1:-1, :-2] + z[1:-1, 2:] + z[:-2, 1:-1] + z[2:, 1:-1] - 4*z[1:-1, 1:-1]
    diagonal = np.diff(np.diff(z, axis=0), axis=1)
    noise = np.median(np.abs(diagonal)) / (2 * .67449)
    return float(lap.var()), float(noise), max(0., min(grid_step(z), grid_step(z.T)))


def analyze(stream, width, height, policy):
    size = width * height
    if not 0 < size <= 67108864:
        raise ValueError("Unsupported frame dimensions")
    previous = None
    total = repeats = longest = run = sampled = usable = 0
    first_repeat = None
    checks = {"blur": policy["blur_floor"], "noise": policy["noise_limit"],
              "blocking": policy["block_limit"]}
    hits = {k: 0 for k in checks}
    first = {k: None for k in checks}
    worst = {k: None for k in checks}
    spans = {**{k: [] for k in checks}, "duplicates": []}
    active = {k: None for k in checks}

    def close_repeat(stop):
        if run >= policy["repeat_run"]:
            spans["duplicates"].append([stop - run - 1, stop])

    while raw := stream.read(size):
        if len(raw) != size:
            raise ValueError("Truncated decoded video frame")
        frame = np.frombuffer(raw, np.uint8).reshape(height, width)
        if raw == previous and frame.max() > 25:
            repeats += 1
            run += 1
            longest = max(longest, run)
            if run == policy["repeat_run"] and first_repeat is None:
                first_repeat = total - run + 1
        else:
            close_repeat(total)
            run = 0
        previous = raw
        if total % STRIDE == 0:
            sampled += 1
            values = scores(frame)
            if values is None:
                active = {k: None for k in checks}
            else:
                usable += 1
                for k, val in zip(checks, values):
                    choose = min if k == "blur" else max
                    worst[k] = val if worst[k] is None else choose(worst[k], val)
                    if (val < checks[k] if k == "blur" else val > checks[k]):
                        hits[k] += 1
                        if first[k] is None:
                            first[k] = total
                        if active[k] is None:
                            active[k] = [total, total, val]
                            spans[k].append(active[k])
                        active[k][1] = total + STRIDE
                        active[k][2] = choose(active[k][2], val)
                    else:
                        active[k] = None
        total += 1
    if not total:
        raise ValueError("No video frames")
    close_repeat(total)
    for k in checks:
        for span in spans[k]:
            span[1] = min(span[1], total)
    flags = [k for k in checks if hits[k] >= 2]
    if first_repeat is not None:
        flags.append("duplicates")
    first["duplicates"] = first_repeat
    return {"frames": total, "sampled": sampled, "usable": usable, "stride": STRIDE,
            "hits": hits, "first_frame": first, "repeats": repeats, "longest_run": longest,
            "worst": {k: round(v, 3) if v is not None else None for k, v in worst.items()},
            "spans": spans}, flags


def decode(source, video, policy):
    """Return metrics, flags and FFmpeg's black and freeze log from a single decode."""
    filters = (f"blackdetect=d={policy['black_s']}:pic_th=0.98:pix_th=0.10,"
               f"freezedetect=d={policy['freeze_s']}:n={policy['freeze_db']}dB")
    args = ["ffmpeg", "-nostdin", "-nostats", "-hide_banner", "-xerror", "-noautorotate", *source,
            "-map", f"0:{video['index']}", "-vf", filters, "-fps_mode", "passthrough",
            "-pix_fmt", "gray", "-c:v", "rawvideo", "-threads:v", "1", "-f", "rawvideo", "pipe:1"]
    with tempfile.TemporaryFile() as err, subprocess.Popen(
            args, stdout=subprocess.PIPE, stderr=err) as proc:
        timer = threading.Timer(600, proc.kill)
        timer.start()
        try:
            metrics, flags = analyze(proc.stdout, video["width"], video["height"], policy)
            if proc.wait():
                raise ValueError("Video decode failed or timed out")
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
        err.seek(0)
        return metrics, flags, err.read().decode("utf-8", "replace")
