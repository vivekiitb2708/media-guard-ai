"""Export an editor-facing PDF from a MediaGuard 0.1.0 to 0.3.0 scan."""
import argparse
import json
from html import escape
from pathlib import Path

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


def generate(data, title, output):
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import KeepTogether, SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer
    from reportlab.lib.pagesizes import A4

    if data["version"] not in ("0.1.0", "0.2.0", "0.3.0") or not data["files"]:
        raise ValueError("Expected a nonempty 0.1.0 to 0.3.0 scan")
    doc = SimpleDocTemplate(output, pagesize=A4, leftMargin=40, rightMargin=40,
                            topMargin=45, bottomMargin=54, title=title)
    navy, teal = "#112B40", "#006B5E"

    def p(text, size=10, bold=False, color=navy):
        style = ParagraphStyle("line", fontName="Helvetica-Bold" if bold else "Helvetica",
                               fontSize=size, leading=size*1.35, textColor=colors.HexColor(color))
        return Paragraph(escape(str(text)), style)

    def footer(canvas, document):
        canvas.setFillColor(colors.HexColor(teal))
        canvas.setFont("Helvetica", 9)
        canvas.drawString(46, 28, "MediaGuard AI   /   Automated technical review")
        canvas.drawRightString(550, 28, f"Page {document.page}")

    rows = data["files"]
    verdicts = [f.get("verdict", f["status"]) for f in rows]
    counts = [verdicts.count(s) for s in ("review","pass","error","fail")]
    body = [p("MEDIAGUARD AI    /    DELIVERY CHECK", 10, True, teal), Spacer(1, 8),
            p(title, 22, True), Spacer(1, 8),
            p(f"{len(rows)} files scanned    |    {counts[3]} failed    |    {counts[0]} to review    |    {counts[1]} passed    |    {counts[2]} errors", 12, True, teal),
            Spacer(1, 8), p("Times are minutes and seconds. Confirm each flag against the source before changing the edit. A pass covers only the checks listed below."), Spacer(1, 14)]
    spec = data.get("spec")
    if spec:
        body.append(p(f"Checked against: {spec['name']}", 11, True))
        body.append(p("Rules checked: " + ", ".join(spec["checked"]) + ".", 9))
        if spec["not_checked"]:
            body.append(p("Not in this spec, so not checked: " + ", ".join(spec["not_checked"]) + ".", 9))
        body.append(Spacer(1, 12))
    for row in rows:
        label = {"error":"ERROR", "review":"REVIEW", "pass":"PASS", "fail":"FAIL"}[row.get("verdict", row["status"])]
        items = [[p(row["name"], 11, True, "#ffffff"), "", p(label, 10, True, "#ffffff")]]
        for location, kind, action in findings(row):
            items.append([p(location, 9), p(kind, 9, True), p(action, 9)])
        if len(items) == 1:
            items.append([p("Whole file", 9), p("No flags", 9), p("Continue with the editorial review.", 9)])
        v = row.get("video_metrics")
        if v:
            size = row["video"]
            rate = row.get("bit_rate")
            rate_text = f"{int(rate)/1000:.1f} kb/s" if rate and rate != "N/A" else "Unknown bitrate"
            items.append([p(f"{size.get('display_width', size['width'])} x {size.get('display_height', size['height'])}", 9), p(rate_text, 9),
                          p(f"{v['usable']}/{v['sampled']} samples scored / {v['repeats']} repeats", 9)])
        m = row.get("audio_metrics")
        if m:
            def value(key, unit):
                return f"{m[key]} {unit}" if m[key] is not None else "N/A"
            detail = f"{sum(m['clip_runs'])} suspected runs"
            if m["left_minus_right_db"] is not None:
                detail += f" / L-R {m['left_minus_right_db']} dB"
            items.append([p(value("integrated_lufs","LUFS"),9), p(value("true_peak_dbtp","dBTP"),9), p(detail,9)])
        table = Table(items, colWidths=[120,100,283], repeatRows=1)
        table.setStyle(TableStyle([
            ("SPAN",(0,0),(1,0)), ("BACKGROUND",(0,0),(-1,0),colors.HexColor(navy)),
            ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.HexColor("#EDF5F5"),colors.HexColor("#F6F9FB")]),
            ("VALIGN",(0,0),(-1,-1),"MIDDLE"), ("TOPPADDING",(0,0),(-1,-1),5),
            ("BOTTOMPADDING",(0,0),(-1,-1),5)]))
        body.append(KeepTogether([table, Spacer(1, 10)]))
    q = data["policy"]
    body.extend([p("Detection settings", 10, True, teal),
                 p(f"Black frames from {q['black_s']} s, freeze from {q['freeze_s']} s, silence from {q['silence_s']} s. "
                   f"Check missing audio and start gaps above {q['max_start_gap_ms']} ms. Stream timing alone cannot verify lip sync.", 9)])
    if "imbalance_db" in q:
        clip_note = "" if all("findings" in f for f in rows) else "Clipping times are relative to audio start. "
        body.append(p(f"Stereo review above {q['imbalance_db']} dB or one silent side. {clip_note}Confirm suspected clipping manually.", 9))
    if "repeat_run" in q:
        bounds = [f"{label} {q[k]}" for k, label in (("min_width", "min width"), ("min_height", "min height"),
                  ("min_kbps", "min kb/s"), ("max_kbps", "max kb/s")) if q[k]]
        limits = "Delivery limits: " + ", ".join(bounds) if bounds else "No resolution or bitrate limits set"
        if spec:
            limits = "Delivery rules come from the spec named above"
        body.append(p(f"Frame numbers start at zero. Two sampled hits trigger review for sharpness below {q['blur_floor']}, noise above {q['noise_limit']} or grid edges above {q['block_limit']}. "
                      f"Review after {q['repeat_run']} consecutive repeated grayscale frames. "
                      f"{limits}.", 9))
    doc.build(body, onFirstPage=footer, onLaterPages=footer)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("report", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--title", default="Pre-delivery technical review")
    args = cli.parse_args(argv)
    from io import BytesIO
    buffer = BytesIO()
    generate(json.loads(args.report.read_text(encoding="utf-8")), args.title, buffer)
    with args.output.open("xb") as f:
        f.write(buffer.getvalue())


if __name__ == "__main__":
    main()
