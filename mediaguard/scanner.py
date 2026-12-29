"""Local quality checks for finite media files. Python 3.10+ and FFmpeg."""
import argparse
import json
import math
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from importlib.util import find_spec
from pathlib import Path

from . import __version__
from . import audio as mg_audio
from . import findings as mg_findings
from . import spec as mg_spec
from . import video as mg_video

VERSION = "0.3.0"  # Report format, not the tool version.
NUMBER = r"(-?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?\d+)?)"
POLICY = {**mg_video.DEFAULTS, "black_s": 0.5, "freeze_s": 0.75, "silence_s": 0.5,
          "quiet_db": -50, "freeze_db": -60, "max_start_gap_ms": 80, "imbalance_db": 6}
DEFAULT_JOBS = max(1, min(4, (os.cpu_count() or 1) // 2))
MEDIA = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".mpg", ".mpeg", ".mxf", ".ts",
         ".3gp", ".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".aif", ".aiff"}
# Fixed messages raised by this project. Anything else may quote a path or decoder text.
SAFE_ERRORS = {"No audio or video stream", "No frames decoded", "No video frames",
               "Unsupported frame dimensions", "Truncated decoded video frame",
               "Video decode failed or timed out", "Audio decode failed or timed out",
               "Invalid audio format", "Invalid PCM sample", "Incomplete or empty PCM"}


class DecoderError(ValueError):
    """FFmpeg or ffprobe rejected the input. The message may contain a local path."""


def execute(args):
    proc = subprocess.run(args, capture_output=True, encoding="utf-8",
                          errors="replace", timeout=600)
    if proc.returncode:
        detail = proc.stderr.strip().splitlines()
        raise DecoderError(detail[-1][:300] if detail else "Decoder failed")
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


def display_size(video):
    """Return width, height and rotation as a player shows them."""
    angle = next((x["rotation"] for x in video.get("side_data_list", []) if "rotation" in x),
                 video.get("tags", {}).get("rotate", 0))
    angle = round(float(angle))
    w, h = video["width"], video["height"]
    return (h, w, angle) if round(angle / 90) % 2 else (w, h, angle)


def display_aspect(video, width, height, angle):
    """Shape on screen, allowing for pixels that are not square."""
    try:
        pixel = Fraction(video.get("sample_aspect_ratio", "1:1").replace(":", "/")) or 1
    except (ValueError, ZeroDivisionError):
        pixel = 1
    return float(Fraction(width, height) * (1 / pixel if round(angle / 90) % 2 else pixel))


def container(form, path):
    """FFmpeg reads several formats with one reader, so use the brand and extension."""
    found = form.get("format_name", "").split(",")
    if "mov" in found:
        brand = form.get("tags", {}).get("major_brand", "qt").strip().lower()
        return "mov" if brand == "qt" else "m4a" if brand.startswith("m4a") else "mp4"
    if "matroska" in found:
        return "webm" if path.suffix.lower() == ".webm" else "mkv"
    return {"mpegts": "ts", "mpeg": "mpg", "mxf_opatom": "mxf"}.get(found[0], found[0])


def expand(paths):
    """List each file once. Search folders for media, skipping hidden entries."""
    found = []
    for path in map(Path, paths):
        if path.is_dir():
            inside = [x for x in path.rglob("*") if x.suffix.lower() in MEDIA and x.is_file()
                      and not any(part.startswith(".") for part in x.relative_to(path).parts)]
            found.extend(sorted(inside, key=lambda x: (len(x.relative_to(path).parts), str(x))))
        else:
            found.append(path)
    return list({path.resolve(): path for path in found}.values())


def labels(paths):
    """Use file names, adding parent folders only where names collide."""
    parts = [Path(path).resolve().parts for path in paths]
    depth = [1] * len(parts)
    while True:
        names = ["/".join(p[-d:]) for p, d in zip(parts, depth)]
        clashes = [i for i, name in enumerate(names) if depth[i] < len(parts[i]) - 1
                   and any(n == name and parts[j] != parts[i] for j, n in enumerate(names))]
        if not clashes:
            return names
        for i in clashes:
            depth[i] += 1


def reason(path, exc):
    """Describe a failure for a shared report without paths or decoder logs."""
    if isinstance(exc, subprocess.TimeoutExpired):
        return "Decoding timed out"
    if not Path(path).is_file():
        return "File not found"
    if isinstance(exc, FileNotFoundError):
        return "FFmpeg or ffprobe is not installed or not on PATH"
    if isinstance(exc, OSError):
        return "File could not be read"
    if isinstance(exc, DecoderError):
        return "Could not decode the file. It may be damaged or in an unsupported format"
    return str(exc) if str(exc) in SAFE_ERRORS else "Unexpected media data"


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
    flags = []
    if video and not audio:
        flags.append("missing_audio")
    gap = None
    if video and audio:
        a, v = (seconds(s.get("start_time")) for s in (audio, video))
        if a is not None and v is not None:
            gap = round((a-v)*1000, 3)
            if abs(gap) > p["max_start_gap_ms"]:
                flags.append("start_gap")
        else:
            flags.append("unknown_start")
    # One process per stream, side by side. Video is decoded only once.
    with ThreadPoolExecutor(max_workers=2) as pool:
        sound = pool.submit(mg_audio.decode, source, audio, p) if audio else None
        picture = pool.submit(mg_video.decode, source, video, p) if video else None
        log, metrics = sound.result() if sound else ("", None)
        visual, detected, video_log = picture.result() if picture else (None, [], "")
    spans = None
    if audio:
        flags.extend(mg_audio.flags(metrics, p["imbalance_db"]))
    if video:
        spans = visual.pop("spans")
        flags.extend(detected)
        wide, high, angle = display_size(video)
        flags.extend(mg_video.delivery_flags({"width": wide, "height": high},
                                             meta["format"].get("bit_rate"), p))
    events = intervals(video_log + "\n" + log, duration)
    origin = seconds(meta["format"].get("start_time")) or 0.
    begins = {f"{kind}_offset": seconds(s.get("start_time"))
              for kind, s in (("video", video), ("audio", audio)) if s}
    offsets = {kind: 0. if at is None else at - origin for kind, at in begins.items()}
    findings = mg_findings.collect(
        flags, events, p, spans=spans, audio=metrics, gap=gap, bitrate=meta["format"].get("bit_rate"),
        video={**video, "display_width": wide, "display_height": high} if video else None, **offsets)
    return {"name": path.name, "duration": duration, "start_gap_ms": gap,
            "video_metrics": visual, "audio_metrics": metrics,
            "bit_rate": meta["format"].get("bit_rate"),
            "container": container(meta["format"], path), "size_bytes": path.stat().st_size,
            "video": {**{k: video.get(k) for k in ("codec_name", "width", "height",
                                                  "avg_frame_rate")},
                      "nominal_frame_rate": video.get("r_frame_rate"),
                      "display_width": wide, "display_height": high,
                      "display_aspect": round(display_aspect(video, wide, high, angle), 4),
                      "rotation": angle} if video else None,
            "audio": {k: audio.get(k) for k in ("codec_name", "channels",
                                                "sample_rate")} if audio else None,
            "flags": flags, "events": events, "findings": findings,
            "status": "review" if flags or events else "pass", "verdict": mg_findings.verdict(findings)}


def examine(path, name, policy):
    try:
        return {**scan(path, policy), "name": name}, None
    except (ValueError, OSError, subprocess.TimeoutExpired, KeyError) as exc:
        why = reason(path, exc)
        return {"name": name, "status": "error", "error": why, "verdict": "error", "events": [],
                "flags": ["scan_error"], "findings": [mg_findings.finding("scan_error", measured=why)]}, exc


def batch(paths, policy=None, spec=None, jobs=1):
    if spec:
        policy = {**(policy or {}), **spec["policy"]}
    rows = []
    paths = list(paths)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for row, exc in pool.map(lambda x: examine(*x, policy), zip(paths, labels(paths))):
            if exc:  # Details stay in the terminal. Shared reports get a short reason.
                print(f"{row['name']}: {exc}", file=sys.stderr)
            rows.append(mg_spec.judge(row, spec) if spec else row)
    report = {"version": VERSION, "tool_version": __version__, "policy": {**POLICY, **(policy or {})}, "files": rows}
    if spec:
        report["spec"] = mg_spec.describe(spec, rows)
    return report


def text(report):
    """Readable result for the terminal."""
    lines = []
    for row in report["files"]:
        lines.append(f"{row['verdict'].upper():<7}{row['name']}")
        for x in row["findings"]:
            level = "waived" if "waived" in x else x["severity"]
            when = "" if x["start"] is None else f" at {x['start']:.2f} s"
            values = x["measured"] or ""
            if x["expected"]:
                values = f"{values}, expected {x['expected']}"
            lines.append(f"       {level}: {x['title']}{when}. {values}".rstrip(" ."))
            if "waived" in x:
                lines.append(f"         {x['waived']['reason']} (approved by {x['waived']['approved_by']})")
    seen = [row["verdict"] for row in report["files"]]
    spec = report["spec"]
    lines += ["", f"{len(seen)} file{'' if len(seen) == 1 else 's'} against {spec['name']}: {seen.count('fail')} failed, "
              f"{seen.count('review')} to review, {seen.count('pass')} passed, {seen.count('error')} could not be scanned"]
    if spec["not_checked"]:
        lines.append("Not in this spec, so not checked: " + ", ".join(spec["not_checked"]))
    for w in spec["unused_waivers"]:
        lines.append(f"Waiver not used: {w['file']}, {w['rule']}")
    return "\n".join(lines)


def workers(value):
    count = int(value)
    if not 1 <= count <= 32:
        raise argparse.ArgumentTypeError("use a number from 1 to 32")
    return count


def check(argv):
    """Judge files against a delivery spec."""
    parser = argparse.ArgumentParser(prog="mediaguard check", description=check.__doc__, epilog=(
        "Exit codes: 0 all passed, 1 a rule failed, 2 a scan or the spec could not be used, 3 review only."))
    parser.add_argument("files", nargs="+", type=Path, help="Media files, or folders to search for media")
    parser.add_argument("--spec", required=True, type=Path, help="Delivery spec in YAML")
    parser.add_argument("--pdf", type=Path, help="Create a new PDF report with a picture of each problem")
    parser.add_argument("--client", help="Client or project name shown in the PDF")
    parser.add_argument("-o", "--output", type=Path, help="Create a new JSON report")
    parser.add_argument("-j", "--jobs", type=workers, default=DEFAULT_JOBS,
                        help=f"Files to scan at once (default {DEFAULT_JOBS}). More jobs use more memory")
    args = parser.parse_args(argv)
    try:
        spec = mg_spec.load(args.spec)
    except mg_spec.SpecError as exc:
        parser.error(f"{args.spec.name} cannot be used:\n  " + str(exc).replace("\n", "\n  "))
    except OSError:
        parser.error(f"Cannot read {args.spec.name}")
    for target in filter(None, (args.output, args.pdf)):
        if target.exists():
            parser.error(f"{target.name} already exists")
    if args.pdf and not find_spec("reportlab"):
        parser.error('PDF reports need one more package: python -m pip install "media-guard-ai[pdf]"')
    files = expand(args.files)
    if not files:
        parser.error("No media files found")
    report = batch(files, spec=spec, jobs=args.jobs)
    if hasattr(sys.stdout, "reconfigure"):  # Some Windows consoles cannot show every file name.
        sys.stdout.reconfigure(errors="replace")
    print(text(report))
    if args.output:
        try:
            with args.output.open("x", encoding="utf-8") as fp:
                fp.write(json.dumps(report, indent=2, allow_nan=False) + "\n")
        except OSError as exc:
            parser.error(str(exc))
    if args.pdf:
        from . import pdf
        try:
            pdf.save(report, "Delivery check", args.pdf, client=args.client,
                     media=dict(zip(labels(files), files)))
        except OSError as exc:
            parser.error(str(exc))
    found = {row["verdict"] for row in report["files"]}
    return next((code for level, code in (("error", 2), ("fail", 1), ("review", 3)) if level in found), 0)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["check"]:
        return check(argv[1:])
    parser = argparse.ArgumentParser(
        prog="mediaguard", description=__doc__, epilog="To judge files against a delivery spec: mediaguard check FILES --spec SPEC.yaml")
    parser.add_argument("--version", action="version", version=f"mediaguard {__version__}")
    parser.add_argument("files", nargs="+", type=Path, help="Media files, or folders to search for media")
    parser.add_argument("-o", "--output", type=Path, help="Create a new JSON report")
    parser.add_argument("-j", "--jobs", type=workers, default=DEFAULT_JOBS,
                        help=f"Files to scan at once (default {DEFAULT_JOBS}). More jobs use more memory")
    for option in ("black_s", "freeze_s", "silence_s", "max_start_gap_ms", "imbalance_db"):
        parser.add_argument("--" + option.replace("_", "-"), type=float, default=POLICY[option])
    for option, default in mg_video.DEFAULTS.items():
        parser.add_argument("--" + option.replace("_", "-"), type=int, default=default)
    args = vars(parser.parse_args(argv))
    files, output, jobs = (args.pop(k) for k in ("files", "output", "jobs"))
    if any(not math.isfinite(v) or v <= 0 for k,v in args.items() if k not in mg_video.DEFAULTS):
        parser.error("Use finite positive thresholds")
    try:
        mg_video.validate(args)
    except ValueError as exc:
        parser.error(str(exc))
    files = expand(files)
    if not files:
        parser.error("No media files found")
    report = batch(files, args, jobs=jobs)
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
