"""Turn raw measurements into one list of timed, explained findings."""
from fractions import Fraction

LIMIT = 50
# rule: (severity, title, suggested fix). A fail breaks a limit the user set.
RULES = {
    "black": ("review", "Black frames", "Check for an intended fade or a missing shot."),
    "freeze": ("review", "Frozen video", "Verify the held frame against the edit timeline."),
    "silence": ("review", "Silence", "Compare with the source for a pause or lost audio."),
    "blur": ("review", "Low detail", "Compare focus and motion blur with the source."),
    "noise": ("review", "High noise", "Check fine texture and grain before denoising."),
    "blocking": ("review", "Block edges", "Check the encoded image for an 8-pixel grid."),
    "duplicates": ("review", "Repeated frames", "Check frame cadence and intentional holds."),
    "clip_risk": ("review", "Possible clipping", "Check the waveform and listen for distortion."),
    "stereo_imbalance": ("review", "Stereo imbalance", "Compare channel levels with the intended pan."),
    "missing_audio": ("review", "No audio track", "Confirm a silent delivery was requested."),
    "start_gap": ("review", "Stream offset", "Check the first spoken cue against the picture."),
    "unknown_start": ("review", "Timing unknown", "Check source timestamps and playback manually."),
    "unknown_bitrate": ("review", "No bitrate", "Inspect the container before delivery."),
    "resolution": ("fail", "Low resolution", "Export again at the required size."),
    "bitrate": ("fail", "Bitrate out of range", "Export again within the required bitrate."),
    # Rules from a delivery spec. Breaking one is always a fail.
    "container": ("fail", "Wrong container", "Export again in an accepted file format."),
    "video_codec": ("fail", "Wrong video codec", "Export again with an accepted video codec."),
    "audio_codec": ("fail", "Wrong audio codec", "Export again with an accepted audio codec."),
    "aspect_ratio": ("fail", "Wrong aspect ratio", "Check the sequence size and export again."),
    "frame_rate": ("fail", "Wrong frame rate", "Export again at an accepted frame rate."),
    "duration_s": ("fail", "Wrong duration", "Trim or extend the edit to fit."),
    "bitrate_kbps": ("fail", "Bitrate out of range", "Export again within the required bitrate."),
    "file_size_mb": ("fail", "File size out of range", "Change the export bitrate or length."),
    "audio_channels": ("fail", "Wrong channel count", "Export again with the required channels."),
    "sample_rate_hz": ("fail", "Wrong sample rate", "Export audio at the required sample rate."),
    "loudness_lufs": ("fail", "Loudness off target", "Adjust the mix to the target and export again."),
    "true_peak_dbtp": ("fail", "True peak out of range", "Apply a true-peak limiter and export again."),
    "filename": ("fail", "Wrong file name", "Rename the file to match the pattern."),
    "missing_video": ("fail", "No video track", "Check that this is the right file."),
    "scan_error": ("error", "Scan failed", "Obtain a readable export and rerun the scan."),
}


def finding(rule, start=None, end=None, measured=None, expected=None, approximate=False,
            severity=None):
    """A null start means the whole file. A null end after a start means end of file."""
    default, title, fix = RULES[rule]
    row = {"rule": rule, "severity": severity or default, "title": title,
           "start": None if start is None else round(start, 3),
           "end": None if end is None else round(end, 3),
           "measured": measured, "expected": expected, "fix": fix}
    if approximate:
        row["approximate"] = True
    return row


def rate(text):
    try:
        value = float(Fraction(text))
    except (TypeError, ValueError, ZeroDivisionError):
        return None
    return value if value > 0 else None


def clock(video, offset=0.):
    """Map a frame number to seconds. Variable frame rate makes this an estimate."""
    average, nominal = rate(video.get("avg_frame_rate")), rate(video.get("r_frame_rate"))
    fps = average or nominal
    if not fps:
        return None, True
    steady = bool(average and nominal and abs(average / nominal - 1) < .001)
    return (lambda n: offset + n / fps), not steady


def limited(rows, rule):
    """Keep long recordings readable without hiding how much was left out."""
    if len(rows) <= LIMIT:
        return rows
    extra = len(rows) - LIMIT
    return rows[:LIMIT] + [finding(rule, measured=f"{extra} more intervals not listed")]


def spatial(rule, spans, policy, seconds, approximate):
    label, key = {"blur": ("sharpness {:.1f}", "blur_floor"), "noise": ("noise {:.1f}", "noise_limit"),
                  "blocking": ("grid step {:.1f}", "block_limit")}[rule]
    expected = f"{'at least' if rule == 'blur' else 'at most'} {policy[key]}"
    return limited([finding(rule, seconds(a), seconds(b), label.format(worst), expected, approximate)
                    for a, b, worst in spans], rule)


def held(spans, policy, seconds, approximate, events, step):
    """Drop repeats already explained by a freeze or blackout on the same frames."""
    known = [(e["start"], float("inf") if e["end"] is None else e["end"])
             for e in events if e["kind"] in ("freeze", "black")]
    slack = 1.5 * step
    rows = []
    for a, b in spans:
        start, end = seconds(a), seconds(b)
        if any(s - slack <= start and end <= e + slack for s, e in known):
            continue
        rows.append(finding("duplicates", start, end, f"{b - a - 1} repeats",
                            f"fewer than {policy['repeat_run']} in a row", approximate))
    return limited(rows, "duplicates")


def collect(flags, events, policy, *, spans=None, video=None, audio=None, bitrate=None,
            gap=None, video_offset=0., audio_offset=0.):
    out = []
    limits = {"black": "black_s", "freeze": "freeze_s", "silence": "silence_s"}
    for e in events:
        length = "to end of file" if e["end"] is None else f"{e['end'] - e['start']:.2f} s"
        out.append(finding(e["kind"], e["start"], e["end"], length,
                           f"shorter than {policy[limits[e['kind']]]:g} s"))
    seconds, approximate = clock(video, video_offset) if video else (None, True)
    for flag in flags:
        if flag in ("blur", "noise", "blocking", "duplicates"):
            if seconds is None:
                out.append(finding(flag))
            elif flag == "duplicates":
                out.extend(held(spans[flag], policy, seconds, approximate, events,
                                seconds(1) - seconds(0)))
            else:
                out.extend(spatial(flag, spans[flag], policy, seconds, approximate))
        elif flag == "clip_risk":
            for i, count in enumerate(audio["clip_runs"]):
                if count:
                    out.append(finding(flag, audio_offset + audio["first_clip_s"][i],
                                       audio_offset + audio["last_clip_s"][i],
                                       f"{count} suspected runs, channel {i + 1}", "none"))
        elif flag == "stereo_imbalance":
            delta = audio["left_minus_right_db"]
            out.append(finding(flag, measured="one silent channel" if delta is None
                               else f"{delta:+.1f} dB left minus right",
                               expected=f"within {policy['imbalance_db']:g} dB"))
        elif flag == "start_gap":
            out.append(finding(flag, measured=f"{gap:+g} ms",
                               expected=f"within {policy['max_start_gap_ms']:g} ms"))
        elif flag == "resolution":
            out.append(finding(flag, measured=f"{video['display_width']}x{video['display_height']}",
                               expected=f"at least {policy['min_width']}x{policy['min_height']}"))
        elif flag == "bitrate":
            top = f" to {policy['max_kbps']}" if policy["max_kbps"] else " or more"
            out.append(finding(flag, measured=f"{int(bitrate) / 1000:.0f} kb/s",
                               expected=f"{policy['min_kbps']}{top} kb/s"))
        else:
            out.append(finding(flag))
    return ordered(out)


def ordered(findings):
    order = {"error": 0, "fail": 1, "review": 2}
    return sorted(findings, key=lambda x: (order[x["severity"]], x["start"] is not None, x["start"] or 0))


def verdict(findings):
    found = {x["severity"] for x in findings if "waived" not in x}
    return next((level for level in ("error", "fail", "review") if level in found), "pass")
