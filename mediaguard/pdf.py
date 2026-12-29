"""Turn a MediaGuard report into a PDF that a client can read."""
import argparse
import json
from html import escape
from io import BytesIO
from pathlib import Path

from . import pictures

ACTIONS = {
    "blur": ("Low detail", "Compare focus and motion blur with the source."),
    "noise": ("High noise", "Check fine texture and grain before denoising."),
    "blocking": ("Block edges", "Check for an 8-pixel grid in the encoded image."),
    "duplicates": ("Repeated luma", "Check frame cadence and intentional holds."),
    "resolution": ("Low resolution", "Check displayed dimensions against delivery limits."),
    "bitrate": ("Bitrate range", "Check total average bitrate against the brief."),
    "unknown_bitrate": ("No bitrate", "Inspect the container before delivery."),
    "clip_risk": ("Possible clipping", "Check the waveform and listen for distortion."),
    "stereo_imbalance": ("Stereo imbalance", "Compare channel levels with the intended pan."),
    "black": ("Black frames", "Check for an intended fade or a missing shot."),
    "silence": ("Silence", "Compare with the source for a pause or lost audio."),
    "freeze": ("Frozen video", "Verify the held frame against the edit timeline."),
    "missing_audio": ("No audio track", "Confirm a silent delivery was requested."),
    "start_gap": ("Stream offset", "Check the first spoken cue against the picture."),
    "unknown_start": ("Timing unknown", "Check source timestamps and playback manually."),
    "scan_error": ("Scan failed", "Obtain a readable export and rerun the scan."),
}


def stamp(value):
    if value is None:
        return "EOF"
    sign = "-" if value < 0 else ""
    minutes, hundredths = divmod(round(abs(value)*100), 6000)
    return f"{sign}{minutes:02}:{hundredths/100:05.2f}"


def findings(row):
    if "findings" in row:
        for x in row["findings"]:
            location = "Whole file" if x["start"] is None else f"{stamp(x['start'])} - {stamp(x['end'])}"
            if x.get("approximate"):
                location += " (approx.)"
            values = x["measured"] or ""
            if values and x["expected"]:
                values = f"Measured {values}, expected {x['expected']}"
            if "waived" in x:
                w = x["waived"]
                yield (location, x["title"] + " (waived)",
                       f"{values}. Waived: {w['reason']}. Approved by {w['approved_by']}.")
                continue
            yield (location, x["title"], f"{values}. {x['fix']}" if values else x["fix"])
        return
    for flag in row["flags"]:
        location = f"{row['start_gap_ms']:+g} ms" if flag == "start_gap" else "Whole file"
        frame = (row.get("video_metrics") or {}).get("first_frame", {}).get(flag)
        if frame is not None:
            location = f"Frame {frame}"
        if flag == "clip_risk":
            t, ch = min((t, i+1) for i,t in enumerate(row["audio_metrics"]["first_clip_s"])
                        if t is not None)
            location = f"Audio ch {ch} / {stamp(t)}"
        if flag == "scan_error" and row.get("error"):
            yield (location, ACTIONS[flag][0], f"{row['error']}. {ACTIONS[flag][1]}")
            continue
        yield (location, *ACTIONS[flag])
    for event in row["events"]:
        yield (stamp(event["start"]) + " - " + stamp(event["end"]), *ACTIONS[event["kind"]])


INK, MUTED, LINE, WASH = "#0C2030", "#526677", "#D3DCE2", "#F1F5F7"
# verdict: (label, colour, what it means)
VERDICTS = {
    "fail": ("Must fix", "#C22A22", "breaks one of the delivery rules"),
    "review": ("Please check", "#93590A", "may be a fault, or may be intended"),
    "error": ("Could not open", "#C22A22", "needs a new export"),
    "waived": ("Agreed exception", "#526677", "already approved"),
    "pass": ("Ready", "#0B6B50", "met every rule checked"),
}
ORDER = {"error": 0, "fail": 1, "review": 2, "waived": 3, "pass": 4}
RULE_NAMES = {
    "container": "File type", "video_codec": "Video format", "audio_codec": "Audio format",
    "resolution": "Picture size", "aspect_ratio": "Shape", "frame_rate": "Frame rate", "duration_s": "Length",
    "bitrate_kbps": "Bitrate", "file_size_mb": "File size", "audio_channels": "Audio channels",
    "sample_rate_hz": "Sample rate", "loudness_lufs": "Loudness", "true_peak_dbtp": "Peak level",
    "filename": "File name",
}
UNITS = {"frame_rate": " fps", "duration_s": " s", "bitrate_kbps": " kb/s", "file_size_mb": " MB",
         "sample_rate_hz": " Hz", "true_peak_dbtp": " dBTP"}
FAULT_NAMES = {
    "black": "black frames", "freeze": "frozen video", "silence": "silence", "blur": "strong blur",
    "noise": "heavy noise", "blocking": "block edges", "duplicates": "repeated frames",
    "clip_risk": "clipped audio", "stereo_imbalance": "uneven stereo", "start_gap": "late audio",
    "missing_audio": "missing audio",
}
MAX_PICTURES = 40


def clock(value):
    """Short player time, such as 0:08.0."""
    minutes, tenths = divmod(round(max(value, 0) * 10), 600)
    return f"{minutes}:{tenths / 10:04.1f}"


def when(x):
    if x["start"] is None:
        return "Whole file"
    about = "About " if x.get("approximate") else ""
    if x["end"] is None:
        return f"{about}{clock(x['start'])} to the end"
    if clock(x["start"]) == clock(x["end"]):
        return f"{about}{clock(x['start'])}"
    return f"{about}{clock(x['start'])} to {clock(x['end'])}"


def limit(rule, want):
    """Describe a spec value in words."""
    unit = UNITS.get(rule, "")

    def one(value):
        return " x ".join(map(str, value)) if isinstance(value, list) else f"{value:g}" if isinstance(
            value, (int, float)) else str(value)
    if rule == "loudness_lufs":
        low, high = want["target"] - want["tolerance"], want["target"] + want["tolerance"]
        return f"{low:g} to {high:g} LUFS"
    if isinstance(want, dict) and "any" in want:
        want = want["any"]
    if isinstance(want, dict):
        if len(want) == 2:
            return f"{one(want['min'])} to {one(want['max'])}{unit}"
        return ("at least " if "min" in want else "at most ") + one(next(iter(want.values()))) + unit
    values = [one(x) for x in want] if isinstance(want, list) else [one(want)]
    return (" or ".join(filter(None, [", ".join(values[:-1]), values[-1]]))) + unit


def problems(row):
    """Give every report version the same shape."""
    if "findings" in row:
        return [{**x, "level": "waived" if "waived" in x else x["severity"]} for x in row["findings"]]
    level = "error" if row["status"] == "error" else "review"
    return [{"rule": "", "level": level, "title": title, "place": place, "start": None, "end": None,
             "measured": None, "expected": None, "fix": fix} for place, title, fix in findings(row)]


def plural(count, word):
    return f"{count} {word}" + ("" if count == 1 else "s")


def headline(verdicts):
    """Say the result in one sentence."""
    total, bad = len(verdicts), verdicts.count("fail") + verdicts.count("error")
    look = verdicts.count("review")
    if bad:
        return f"{bad} of {plural(total, 'file')} must be fixed before delivery"
    if look:
        return f"Nothing breaks the rules, but {plural(look, 'file')} should be checked"
    return "This file is ready" if total == 1 else f"All {total} files are ready"


def generate(data, title, output, *, client=None, media=None):
    """Write the PDF. media maps report names to local files, so that problems can be pictured."""
    from reportlab.graphics.shapes import Drawing, Line, PolyLine, Rect
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.utils import ImageReader
    from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    if data["version"] not in ("0.1.0", "0.2.0", "0.3.0") or not data["files"]:
        raise ValueError("Expected a nonempty 0.1.0 to 0.3.0 scan")
    media = media or {}
    margin = 44
    wide = A4[0] - 2 * margin
    doc = SimpleDocTemplate(output, pagesize=A4, leftMargin=margin - 6, rightMargin=margin - 6,  # Frames pad by 6.
                            topMargin=38, bottomMargin=50, title=title, author="MediaGuard", subject=client or "")

    def p(text, size=10, bold=False, color=INK, lead=1.4, markup=False):
        style = ParagraphStyle("line", fontName="Helvetica-Bold" if bold else "Helvetica", fontSize=size,
                               leading=size * lead, textColor=colors.HexColor(color), splitLongWords=1)
        return Paragraph(str(text) if markup else escape(str(text)), style)

    def footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor(LINE))
        canvas.line(margin, 42, A4[0] - margin, 42)
        canvas.setFillColor(colors.HexColor(MUTED))
        canvas.setFont("Helvetica", 8.5)
        canvas.drawString(margin, 27, "Checked with MediaGuard. This report covers only the checks it lists.")
        canvas.drawRightString(A4[0] - margin, 27, f"Page {document.page}")
        canvas.restoreState()

    def strip(shots, width):
        """Frames before, during and after, with the faulty one outlined."""
        gap, sizes = 5, [ImageReader(x[1]).getSize() for x in shots]
        ratio = sum(w / h for w, h in sizes)
        height = min(118, (width - gap * (len(shots) - 1)) / ratio)
        cells, notes, widths = [], [], []
        for (at, data_, during), (w, h) in zip(shots, sizes):
            data_.seek(0)
            cells.append(Image(data_, height * w / h, height))
            notes.append(p(clock(at), 8, during, INK if during else MUTED))
            widths.append(height * w / h + gap)
        table = Table([cells, notes], colWidths=widths, hAlign="LEFT")
        style = [("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), gap),
                 ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, 0), 3),
                 ("BOTTOMPADDING", (0, 1), (-1, 1), 0)]
        table.setStyle(TableStyle(style))
        return table

    def wave(levels, x, duration, color, width):
        """The whole soundtrack, with the affected part shaded."""
        height, middle = 62, 31
        art = Drawing(width, height)
        art.add(Rect(0, 0, width, height, fillColor=colors.HexColor(WASH), strokeColor=None))
        start = 0 if x["start"] is None else x["start"]
        end = duration if x["start"] is None or x["end"] is None else x["end"]
        if duration:
            left = min(start / duration, 1) * width
            art.add(Rect(left, 0, max(min(end / duration, 1) * width - left, 2), height, strokeColor=None,
                         fillColor=colors.HexColor(color), fillOpacity=.16))
        step = width / len(levels)
        for i, level in enumerate(levels):
            size = max(level * (middle - 3), .4)
            at = (i + .5) * step
            art.add(Line(at, middle - size, at, middle + size, strokeColor=colors.HexColor(INK),
                         strokeWidth=step * .62))
        # Full scale, so that a quiet mix looks quiet.
        for edge in (3, height - 3):
            art.add(PolyLine([0, edge, width, edge], strokeColor=colors.HexColor(LINE), strokeWidth=.6))
        scale = Table([[p("0:00.0", 8, color=MUTED), Paragraph(clock(duration), ParagraphStyle(
            "end", fontName="Helvetica", fontSize=8, leading=11, alignment=2, textColor=colors.HexColor(MUTED)))]],
            colWidths=[width / 2] * 2)
        scale.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                                   ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
        return [art, scale]

    budget, waves = [MAX_PICTURES], {}

    def evidence(row, x, color):
        """Return (picture, width) or None. A missing picture never stops the report."""
        path, rule = media.get(row["name"]), x["rule"]
        duration = row.get("duration") or 0
        if not path or not rule or rule in pictures.NONE or budget[0] < 1:
            return None
        if rule in pictures.SOUND:
            if row["name"] not in waves:
                waves[row["name"]] = pictures.waveform(path)
            if not waves[row["name"]]:
                return None
            budget[0] -= 1
            return wave(waves[row["name"]], x, duration, color, 210), 210
        shots = pictures.frames(path, x["start"], x["end"], duration) if row.get("video") else []
        if not shots:
            return None
        budget[0] -= 1
        landscape = row["video"].get("display_width", row["video"]["width"]) > row["video"].get(
            "display_height", row["video"]["height"])
        width = 300 if landscape and len(shots) > 1 else 210
        return strip(shots, width), width

    def card(row, x):
        label, color, _ = VERDICTS[x["level"]]
        words = [p(f'<font color="{color}">{escape(label)}</font>', 9, True, markup=True),
                 p(x["title"], 13, True, lead=1.25), p(row["name"], 9.5, color=MUTED), Spacer(1, 5)]
        facts = [("Where", x.get("place") or when(x))]
        if x["measured"]:
            facts.append(("Found", x["measured"]))
        if x["expected"]:
            facts.append(("Should be", x["expected"]))
        if "waived" in x:
            facts += [("Reason", x["waived"]["reason"]), ("Approved by", x["waived"]["approved_by"])]
        else:
            facts.append(("What to do", x["fix"]))
        picture = evidence(row, x, color)
        room = wide - 12 - (picture[1] + 14 if picture else 0)
        table = Table([[p(k, 9, color=MUTED), p(v, 9.5, k == "Found")] for k, v in facts],
                      colWidths=[62, room - 62], hAlign="LEFT")
        table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                   ("RIGHTPADDING", (0, 0), (-1, -1), 4), ("TOPPADDING", (0, 0), (-1, -1), 1.5),
                                   ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)]))
        words.append(table)
        cells, widths = [words], [room]
        if picture:
            cells, widths = [picture[0], words], [picture[1] + 14, room]
        outer = Table([cells], colWidths=[widths[0] + 12, *widths[1:]])
        outer.setStyle(TableStyle([
            ("LINEBEFORE", (0, 0), (0, -1), 3, colors.HexColor(color)), ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (0, -1), 12), ("LEFTPADDING", (1, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 2),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
        return [outer, Spacer(1, 14)]

    def grid(rows_, widths, header=True):
        table = Table(rows_, colWidths=widths, repeatRows=1 if header else 0, hAlign="LEFT")
        table.setStyle(TableStyle([
            ("LINEBELOW", (0, 0), (-1, -1), .6, colors.HexColor(LINE)), ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
        return table

    def section(text, *follow):
        return KeepTogether([Spacer(1, 10), p(text, 15, True), Spacer(1, 7), *follow])

    rows = data["files"]
    spec = data.get("spec")
    verdicts = [f.get("verdict", f["status"]) for f in rows]
    worst = min(verdicts, key=ORDER.get)
    body = [p(title, 10.5, True), p(" / ".join(filter(None, [client, spec and spec["name"]])) or
                                    "General technical check", 10.5, color=MUTED), Spacer(1, 20),
            p(headline(verdicts), 24, True, VERDICTS[worst][1] if worst != "review" else INK, 1.16), Spacer(1, 16)]
    summary = []
    for key in ("fail", "error", "review", "pass"):
        names = [f["name"] for f, v in zip(rows, verdicts) if v == key]
        if names:
            label, color, meaning = VERDICTS[key]
            shown = ", ".join(names[:12]) + (f" and {len(names) - 12} more" if len(names) > 12 else "")
            summary.append([p(len(names), 17, True, color, 1.1),
                            [p(label, 10.5, True, color), p(meaning, 9, color=MUTED)], p(shown, 10)])
    body += [grid(summary, [34, 150, wide - 184], False), Spacer(1, 10)]

    entries = sorted(((row, x) for row in rows for x in problems(row)), key=lambda e: ORDER[e[1]["level"]])
    todo = [e for e in entries if e[1]["level"] != "waived"]
    if todo:
        first, *rest = [card(*e) for e in todo]
        body += [section("What to look at", *first), *map(KeepTogether, rest)]
    agreed = [e for e in entries if e[1]["level"] == "waived"]
    if agreed:
        first, *rest = [card(*e) for e in agreed]
        body += [section("Agreed exceptions", *first), *map(KeepTogether, rest)]

    if spec:
        values = spec.get("rules", {})
        cells = [[p(RULE_NAMES.get(r, r), 9.5, color=MUTED), p(limit(r, values[r]) if r in values else "Checked", 9.5)]
                 for r in spec["checked"]]
        half = (len(cells) + 1) // 2
        pairs = [left + (right or ["", ""]) for left, right in zip(cells[:half], cells[half:] + [None])]
        body.append(section("Rules checked", grid(pairs, [84, wide / 2 - 84] * 2, False)))
    off = set(spec.get("off", [])) if spec else set()
    faults = [name for key, name in FAULT_NAMES.items() if key not in off]
    scope = [p("Every file was also screened for " + ", ".join(faults[:-1]) + f" and {faults[-1]}.", 10)]
    if spec and spec["not_checked"]:
        scope += [Spacer(1, 5), p("Not in your rules, so not checked: " + ", ".join(
            RULE_NAMES.get(r, r).lower() for r in spec["not_checked"]) + ".", 10)]
    scope += [Spacer(1, 5), p("Not covered: spelling, captions, lip sync, creative quality, mild blur and very short "
                              "stutters. Please watch each file once before you send it.", 10)]
    body.append(section("What this report covers", *scope))

    def number(value, unit):
        return "-" if value is None else f"{value:g} {unit}"

    table = [[p(x, 8.5, color=MUTED) for x in ("File", "Size", "Length", "Bitrate", "Loudness", "Peak")]]
    for row in rows:
        v, m, rate = row.get("video") or {}, row.get("audio_metrics") or {}, row.get("bit_rate")
        size = f"{v.get('display_width', v['width'])} x {v.get('display_height', v['height'])}" if v else "-"
        rate = f"{int(rate) / 1000:,.0f} kb/s" if rate and str(rate).isdigit() else "-"
        length = clock(row["duration"]) if row.get("duration") else "-"
        table.append([p(x, 9) for x in (row["name"], size, length, rate, number(m.get("integrated_lufs"), "LUFS"),
                                        number(m.get("true_peak_dbtp"), "dBTP"))])
    body.append(section("Measurements"))
    body.append(grid(table, [wide - 340, 74, 50, 74, 76, 66]))
    q = data["policy"]
    detail = (f"Detection settings: black from {q['black_s']:g} s, freeze from {q['freeze_s']:g} s, silence from "
              f"{q['silence_s']:g} s, audio offset above {q['max_start_gap_ms']:g} ms.")
    if "imbalance_db" in q:
        detail += f" Stereo difference above {q['imbalance_db']:g} dB."
    if "repeat_run" in q:
        detail += (f" Sharpness below {q['blur_floor']:g}, noise above {q['noise_limit']:g}, block edges above "
                   f"{q['block_limit']:g}, or {q['repeat_run']} repeated frames in a row.")
    if data.get("tool_version"):
        detail += f" MediaGuard {data['tool_version']}."
    body += [Spacer(1, 8), p(detail, 8.5, color=MUTED)]
    doc.build(body, onFirstPage=footer, onLaterPages=footer)


def locate(names, folder):
    """Match report names to files in a folder. An ambiguous name gets no picture."""
    files = [x for x in Path(folder).rglob("*") if x.is_file()]
    found = {}
    for name in names:
        parts = tuple(name.split("/"))
        hits = [x for x in files if x.parts[-len(parts):] == parts]
        if len(hits) == 1:
            found[name] = hits[0]
    return found


def save(data, title, path, **options):
    buffer = BytesIO()
    generate(data, title, buffer, **options)
    with Path(path).open("xb") as f:
        f.write(buffer.getvalue())


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("report", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--title", default="Delivery check")
    cli.add_argument("--client", help="Client or project name shown under the title")
    cli.add_argument("--media", type=Path, help="Folder holding the scanned files, to add pictures of each problem")
    args = cli.parse_args(argv)
    data = json.loads(args.report.read_text(encoding="utf-8"))
    media = locate([f["name"] for f in data["files"]], args.media) if args.media else None
    save(data, args.title, args.output, client=args.client, media=media)


if __name__ == "__main__":
    main()
