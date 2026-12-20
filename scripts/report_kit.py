"""Shared layout kit for the TweetXFind PDFs (black and gold glass theme).

Used by scripts/build_reports.py. Content flows without forced page breaks so that
no page is left mostly empty. Code listings are read from the repository at build time.
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image, KeepTogether, Paragraph, Preformatted, Spacer, Table, TableStyle,
)

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "docs" / "report" / "screenshots"
EVID = ROOT / "docs" / "report" / "evidence"

BLACK = colors.HexColor("#050505")
GOLD = colors.HexColor("#D4AF37")
GOLD_HI = colors.HexColor("#F5D27A")
GOLD_LO = colors.HexColor("#7A5C17")
TEXT = colors.HexColor("#EDE6D0")
MUTED = colors.HexColor("#A89B78")

PAGE_W, PAGE_H = A4
MARGIN = 18 * mm
W = PAGE_W - 2 * MARGIN

FOOTER = {"label": "TweetXFind"}


def _lerp(c1, c2, t):
    return colors.Color(c1.red + (c2.red - c1.red) * t,
                        c1.green + (c2.green - c1.green) * t,
                        c1.blue + (c2.blue - c1.blue) * t)


def gold_band(c, x, y, w, h, steps=48):
    strip = h / steps
    for i in range(steps):
        c.setFillColor(_lerp(GOLD_LO, GOLD_HI, i / (steps - 1)))
        c.rect(x, y + i * strip, w, strip + 0.5, stroke=0, fill=1)


def on_page(c, doc):
    c.saveState()
    c.setFillColor(BLACK)
    c.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
    for r, a in ((260, 0.035), (190, 0.03), (120, 0.03)):
        c.setFillColor(colors.Color(0.83, 0.69, 0.22, a))
        c.circle(PAGE_W * 0.85, PAGE_H * 0.95, r * mm / 2.2, stroke=0, fill=1)
    c.setFillColor(colors.Color(0.83, 0.69, 0.22, 0.025))
    c.circle(PAGE_W * 0.05, PAGE_H * 0.08, 90 * mm, stroke=0, fill=1)
    gold_band(c, MARGIN, PAGE_H - 12 * mm, W, 0.8 * mm)
    c.setStrokeColor(colors.Color(0.83, 0.69, 0.22, 0.35))
    c.setLineWidth(0.5)
    c.line(MARGIN, 14 * mm, PAGE_W - MARGIN, 14 * mm)
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 7.5)
    c.drawString(MARGIN, 9 * mm, FOOTER["label"])
    c.drawRightString(PAGE_W - MARGIN, 9 * mm, f"page {doc.page}")
    c.restoreState()


S = {
    "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=34, leading=40,
                            textColor=GOLD_HI, spaceAfter=6),
    "subtitle": ParagraphStyle("subtitle", fontName="Helvetica", fontSize=12.5, leading=18,
                               textColor=TEXT, spaceAfter=4),
    "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=17, leading=22,
                         textColor=GOLD_HI, spaceBefore=10, spaceAfter=6),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=11.5, leading=15,
                         textColor=GOLD, spaceBefore=8, spaceAfter=4),
    "h3": ParagraphStyle("h3", fontName="Helvetica-Bold", fontSize=9.8, leading=13,
                         textColor=GOLD_HI, spaceBefore=5, spaceAfter=2),
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=9.4, leading=14,
                           textColor=TEXT, spaceAfter=5),
    "small": ParagraphStyle("small", fontName="Helvetica", fontSize=8.2, leading=11.4,
                            textColor=MUTED, spaceAfter=4),
    "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=8.1, leading=11,
                           textColor=TEXT),
    "cellh": ParagraphStyle("cellh", fontName="Helvetica-Bold", fontSize=8.1, leading=11,
                            textColor=BLACK),
    "bullet": ParagraphStyle("bullet", fontName="Helvetica", fontSize=9.2, leading=13.4,
                             textColor=TEXT, leftIndent=12, bulletIndent=2, spaceAfter=2.5),
}

CAPTION = ParagraphStyle("caption", fontName="Helvetica", fontSize=8.2, leading=11.4,
                         textColor=MUTED, spaceAfter=4)

CODE_STYLE = {"fontName": "Courier", "fontSize": 6.9, "leading": 8.6, "textColor": GOLD_HI}


def P(text, style="body"):
    return Paragraph(text, S[style])


def bullets(items):
    return [Paragraph(i, S["bullet"], bulletText="•") for i in items]


def glass(flowables, pad=10):
    inner = Table([[flowables]], colWidths=[W - 2 * pad])
    inner.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.Color(1, 1, 1, 0.045)),
        ("BOX", (0, 0), (-1, -1), 0.7, colors.Color(0.83, 0.69, 0.22, 0.55)),
        ("LINEABOVE", (0, 0), (-1, 0), 1.2, colors.Color(0.96, 0.82, 0.48, 0.9)),
        ("LEFTPADDING", (0, 0), (-1, -1), pad), ("RIGHTPADDING", (0, 0), (-1, -1), pad),
        ("TOPPADDING", (0, 0), (-1, -1), pad), ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
    ]))
    return inner


def grid(rows, col_widths):
    data = [[Paragraph(str(c), S["cellh"] if r == 0 else S["cell"]) for c in row]
            for r, row in enumerate(rows)]
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.Color(0.83, 0.69, 0.22, 0.25)),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("BACKGROUND", (0, 0), (-1, 0), GOLD),
        ("BACKGROUND", (0, 1), (-1, -1), colors.Color(1, 1, 1, 0.035)),
    ]))
    return t


def shot(name, caption, max_h=86 * mm):
    img = Image(str(SHOTS / name))
    ratio = img.imageHeight / img.imageWidth
    w = min(W * 0.7, max_h / ratio)
    img.drawWidth, img.drawHeight = w, w * ratio
    return KeepTogether([img, Spacer(1, 2), P(caption, "small"), Spacer(1, 4)])


def code(path_rel, start=1, end=None, title=None):
    """Listing of a repository file, read at build time, with line numbers."""
    lines = (ROOT / path_rel).read_text(encoding="utf-8").splitlines()
    end = end or len(lines)
    out = []
    for n in range(start, min(end, len(lines)) + 1):
        out.append(f"{n:4d}  {lines[n - 1].replace(chr(9), '    ')[:118]}")
    head = Paragraph(f"<b>{title or path_rel}</b>, lines {start} to {min(end, len(lines))}", CAPTION)
    return [head, Preformatted("\n".join(out), ParagraphStyle("c", **CODE_STYLE)), Spacer(1, 6)]


def evidence_text(name, start=1, end=None, title=None, width=118):
    """Verbatim excerpt of a text file from docs/report/evidence."""
    lines = (EVID / name).read_text(encoding="utf-8", errors="replace").splitlines()
    end = end or len(lines)
    body = "\n".join(line[:width] for line in lines[start - 1:end])
    return [
        Paragraph(f"<b>{title or name}</b>, lines {start} to {min(end, len(lines))}", CAPTION),
        Preformatted(body, ParagraphStyle("e", **CODE_STYLE)),
        Spacer(1, 6),
    ]
