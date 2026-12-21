"""Local quality checks for finite media files. Python 3.10+ and FFmpeg."""
import argparse
import mg_audio
import mg_video
import json
import math
import re
import subprocess
import sys
from pathlib import Path

VERSION = "0.3.0"
NUMBER = r"(-?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?\d+)?)"
POLICY = {**mg_video.DEFAULTS, "black_s": 0.5, "freeze_s": 0.75, "silence_s": 0.5,
          "quiet_db": -50, "freeze_db": -60, "max_start_gap_ms": 80, "imbalance_db": 6}


def execute(args):
    proc = subprocess.run(args, capture_output=True, encoding="utf-8",
                          errors="replace", timeout=600)
    if proc.returncode:
        detail = proc.stderr.strip().splitlines()
        raise ValueError(detail[-1][:300] if detail else "Decoder failed")
    return proc


def seconds(value):
    if value in (None, "N/A"):
        return None
    result = float(value)
    return result if math.isfinite(result) else None


def intervals(log, duration):
    """Parse FFmpeg filter events. Fold freezes fully inside a blackout."""
    findings, starts = [], {}

    def add(kind, start, end):
        if end is not None and end <= start:
            return
        findings.append({"kind": kind, "start": round(start, 4),
                         "end": None if end is None else round(end, 4)})

    for line in log.splitlines():
        if not re.match(r"^\[(?:Parsed_)?(?:blackdetect|freezedetect|silencedetect)", line):
            continue
        black = re.search(r"black_start:\s*" + NUMBER + r"\s+black_end:\s*" + NUMBER, line)
        if black:
            add("black", *map(float, black.groups()))
        match = re.search(r"(freeze|silence)_(start|end):\s*" + NUMBER, line)
        if match:
            kind, edge, value = match.groups()
            if edge == "start":
                starts[kind] = float(value)
            elif kind in starts:
                add(kind, starts.pop(kind), float(value))
    for kind, start in starts.items():
        add(kind, start, duration if duration and duration > start else None)
    blackouts = [x for x in findings if x["kind"] == "black"]

    def covered(event):
        return event["kind"] == "freeze" and event["end"] is not None and any(
            b["start"] <= event["start"] and b["end"] >= event["end"] for b in blackouts)

    return sorted((x for x in findings if not covered(x)), key=lambda x: x["start"])


def scan(path, policy=None):
    path = Path(path).resolve()
    if not path.is_file():
        raise ValueError("Expected a local file")
    p = {**POLICY, **(policy or {})}
    for key in ("black_s", "freeze_s", "silence_s", "max_start_gap_ms", "imbalance_db"):
        if not math.isfinite(p[key]) or p[key] <= 0:
            raise ValueError("Durations and timing limit must be positive and finite")
    mg_video.validate(p)
    source = ["-protocol_whitelist", "file", "-i", str(path)]
    meta = json.loads(execute(["ffprobe", "-v", "error", "-show_streams",
                               "-show_format", "-of", "json", *source]).stdout)
    streams = meta.get("streams", [])
    video = next((s for s in streams if s["codec_type"] == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)
    audio = next((s for s in streams if s["codec_type"] == "audio"), None)
    if not video and not audio:
        raise ValueError("No audio or video stream")
    duration = seconds(meta["format"].get("duration"))
    cmd = ["ffmpeg", "-nostdin", "-nostats", "-hide_banner", "-xerror", *source]
    flags = []
    if video:
        filters = (f"blackdetect=d={p['black_s']}:pic_th=0.98:pix_th=0.10,"
                   f"freezedetect=d={p['freeze_s']}:n={p['freeze_db']}dB")
        cmd.extend(["-map", f"0:{video['index']}", "-vf", filters])
        if not audio:
            flags.append("missing_audio")
    if audio:
        cmd.extend(["-map", f"0:{audio['index']}", "-af",
                    f"silencedetect=n={p['quiet_db']}dB:d={p['silence_s']},ebur128=peak=true:framelog=verbose"])
    gap = None
    if video and audio:
        a, v = (seconds(s.get("start_time")) for s in (audio, video))
        if a is not None and v is not None:
            gap = round((a-v)*1000, 3)
            if abs(gap) > p["max_start_gap_ms"]:
                flags.append("start_gap")
        else:
            flags.append("unknown_start")
    cmd.extend(["-f", "null", "-"])
    metrics = None
    if audio:
        log, metrics = mg_audio.decode(cmd, audio)
        flags.extend(mg_audio.flags(metrics, p["imbalance_db"]))
    else:
        log = execute(cmd).stderr
    if "Output file is empty" in log or "nothing was encoded" in log:
        raise ValueError("No frames decoded")
    visual = None
    if video:
        visual, detected = mg_video.decode(source, video, p)
        flags.extend(detected)
        flags.extend(mg_video.delivery_flags(video, meta["format"].get("bit_rate"), p))
    events = intervals(log, duration)
    return {"name": path.name, "duration": duration, "start_gap_ms": gap,
            "video_metrics": visual, "audio_metrics": metrics,
            "bit_rate": meta["format"].get("bit_rate"),
            "video": {k: video.get(k) for k in ("codec_name", "width", "height",
                                                "avg_frame_rate")} if video else None,
            "audio": {k: audio.get(k) for k in ("codec_name", "channels",
                                                "sample_rate")} if audio else None,
            "flags": flags, "events": events, "status": "review" if flags or events else "pass"}


def batch(paths, policy=None):
    rows = []
    for path in paths:
        try:
            rows.append(scan(path, policy))
        except (ValueError, OSError, subprocess.TimeoutExpired, KeyError) as exc:
            # Do not include local paths or arbitrary decoder logs in shared reports.
            print(f"{Path(path).name}: {exc}", file=sys.stderr)
            rows.append({"name": Path(path).name, "status": "error",
                         "events": [], "flags": ["scan_error"]})
    return {"version": VERSION, "policy": {**POLICY, **(policy or {})}, "files": rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("-o", "--output", type=Path, help="Create a new JSON report")
    for option in ("black_s", "freeze_s", "silence_s", "max_start_gap_ms", "imbalance_db"):
        parser.add_argument("--" + option.replace("_", "-"), type=float, default=POLICY[option])
    for option, default in mg_video.DEFAULTS.items():
        parser.add_argument("--" + option.replace("_", "-"), type=int, default=default)
    args = vars(parser.parse_args(argv))
    files, output = args.pop("files"), args.pop("output")
    if any(not math.isfinite(v) or v <= 0 for k,v in args.items() if k not in mg_video.DEFAULTS):
        parser.error("Use finite positive thresholds")
    try:
        mg_video.validate(args)
    except ValueError as exc:
        parser.error(str(exc))
    report = batch(files, args)
    data = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if output:
        try:
            with output.open("x", encoding="utf-8") as fp:
                fp.write(data)
        except OSError as exc:
            parser.error(str(exc))
    else:
        print(data, end="")
    return max({"pass": 0, "review": 1, "error": 2}[row["status"]] for row in report["files"])


if __name__ == "__main__":
    sys.exit(main())
