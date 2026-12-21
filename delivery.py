"""Export an editor-facing PDF from a MediaGuard 0.1.0 scan."""
import argparse
import json
from html import escape
from pathlib import Path

ACTIONS = {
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
    for flag in row["flags"]:
        location = f"{row['start_gap_ms']:+g} ms" if flag == "start_gap" else "Whole file"
        yield (location, *ACTIONS[flag])
    for event in row["events"]:
        yield (stamp(event["start"]) + " - " + stamp(event["end"]), *ACTIONS[event["kind"]])


def generate(data, title, output):
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer
    from reportlab.lib.pagesizes import A4

    if data["version"] != "0.1.0" or not data["files"]:
        raise ValueError("Expected a nonempty 0.1.0 scan")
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
    counts = [sum(f["status"] == s for f in rows) for s in ("review","pass","error")]
    body = [p("MEDIAGUARD AI    /    DELIVERY CHECK", 10, True, teal), Spacer(1, 8),
            p(title, 22, True), Spacer(1, 8),
            p(f"{len(rows)} files scanned    |    {counts[0]} to review    |    {counts[1]} passed    |    {counts[2]} errors", 12, True, teal),
            Spacer(1, 8), p("Times are minutes and seconds. Confirm each flag against the source before changing the edit. A pass covers only the checks listed below."), Spacer(1, 14)]
    for row in rows:
        label = {"error":"ERROR", "review":"REVIEW", "pass":"PASS"}[row["status"]]
        items = [[p(row["name"], 11, True, "#ffffff"), "", p(label, 10, True, "#ffffff")]]
        for location, kind, action in findings(row):
            items.append([p(location, 9), p(kind, 9, True), p(action, 9)])
        if len(items) == 1:
            items.append([p("Whole file", 9), p("No flags", 9), p("Continue with the editorial review.", 9)])
        table = Table(items, colWidths=[120,100,283], repeatRows=1)
        table.setStyle(TableStyle([
            ("SPAN",(0,0),(1,0)), ("BACKGROUND",(0,0),(-1,0),colors.HexColor(navy)),
            ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.HexColor("#EDF5F5"),colors.HexColor("#F6F9FB")]),
            ("VALIGN",(0,0),(-1,-1),"MIDDLE"), ("TOPPADDING",(0,0),(-1,-1),6),
            ("BOTTOMPADDING",(0,0),(-1,-1),6)]))
        body.extend([table, Spacer(1, 10)])
    q = data["policy"]
    body.extend([p("Detection settings", 10, True, teal),
                 p(f"Black frames from {q['black_s']} s, freeze from {q['freeze_s']} s, silence from {q['silence_s']} s. "
                   f"Check missing audio and start gaps above {q['max_start_gap_ms']} ms. Stream timing alone cannot verify lip sync.", 9)])
    doc.build(body, onFirstPage=footer, onLaterPages=footer)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("report", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--title", default="Pre-delivery technical review")
    args = cli.parse_args()
    from io import BytesIO
    buffer = BytesIO()
    generate(json.loads(args.report.read_text(encoding="utf-8")), args.title, buffer)
    with args.output.open("xb") as f:
        f.write(buffer.getvalue())
