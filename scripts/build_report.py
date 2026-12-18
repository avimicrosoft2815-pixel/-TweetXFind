#!/usr/bin/env python3
"""Build the TweetXFind product report (black and gold glass theme).

Output: docs/report/TweetXFind-Report-v2.pdf
Requires: reportlab (pip install reportlab)
Images: docs/report/screenshots/*.png (captured from the running app)
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "report" / "TweetXFind-Report-v2.pdf"
SHOTS = ROOT / "docs" / "report" / "screenshots"

BLACK = colors.HexColor("#050505")
GOLD = colors.HexColor("#D4AF37")
GOLD_HI = colors.HexColor("#F5D27A")
GOLD_LO = colors.HexColor("#7A5C17")
TEXT = colors.HexColor("#EDE6D0")
MUTED = colors.HexColor("#A89B78")

PAGE_W, PAGE_H = A4
MARGIN = 18 * mm
W = PAGE_W - 2 * MARGIN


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
    c.drawString(MARGIN, 9 * mm, "TweetXFind  |  Product Report  |  v1.0.0")
    c.drawRightString(PAGE_W - MARGIN, 9 * mm, f"page {doc.page}")
    c.restoreState()


S = {
    "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=36, leading=42,
                            textColor=GOLD_HI, spaceAfter=6),
    "subtitle": ParagraphStyle("subtitle", fontName="Helvetica", fontSize=13, leading=19,
                               textColor=TEXT, spaceAfter=4),
    "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=19, leading=24,
                         textColor=GOLD_HI, spaceBefore=4, spaceAfter=8),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12, leading=16,
                         textColor=GOLD, spaceBefore=6, spaceAfter=4),
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=9.6, leading=14.4,
                           textColor=TEXT, spaceAfter=6),
    "small": ParagraphStyle("small", fontName="Helvetica", fontSize=8.2, leading=11.4,
                            textColor=MUTED, spaceAfter=4),
    "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=8.6, leading=11.8, textColor=TEXT),
    "cellh": ParagraphStyle("cellh", fontName="Helvetica-Bold", fontSize=8.6, leading=11.8,
                            textColor=BLACK),
    "bullet": ParagraphStyle("bullet", fontName="Helvetica", fontSize=9.4, leading=13.6,
                             textColor=TEXT, leftIndent=12, bulletIndent=2, spaceAfter=3),
    "code": ParagraphStyle("code", fontName="Courier", fontSize=8.6, leading=12,
                           textColor=GOLD_HI, leftIndent=8, spaceAfter=3),
}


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
        ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("BACKGROUND", (0, 0), (-1, 0), GOLD),
        ("BACKGROUND", (0, 1), (-1, -1), colors.Color(1, 1, 1, 0.035)),
    ]))
    return t


def shot(name, caption, max_h=110 * mm):
    img = Image(str(SHOTS / name))
    ratio = img.imageHeight / img.imageWidth
    w = min(W * 0.62, max_h / ratio)
    img.drawWidth, img.drawHeight = w, w * ratio
    return KeepTogether([img, Spacer(1, 2), P(caption, "small"), Spacer(1, 6)])


def cover():
    return [
        Spacer(1, 34 * mm),
        P("TweetXFind", "title"),
        P("Keyword search across the open web. No account, no API key.", "subtitle"),
        P("Product report: what it does, how to use it, how to run it.", "subtitle"),
        Spacer(1, 10 * mm),
        glass([
            P("<b>Companion video</b>", "h2"),
            P("TweetXFind-Demo-4K.mp4 is a 4K walkthrough of the full interface, with subtitles. "
              "The subtitle file TweetXFind-Demo-4K.srt contains the same text.", "body"),
            P("<b>Scope of this report:</b> the local build, its tests, its interface, and the "
              "policy design. Live results from the sources depend on internet access and on "
              "each source at the time of use.", "small"),
        ]),
        PageBreak(),
    ]


def overview():
    return [
        P("1. What TweetXFind does", "h1"),
        P("TweetXFind is a local search application. You type a keyword and it looks for matching "
          "posts and articles across seven public sources. Results stream into the page as they "
          "come in. You can limit the search to a time window measured in India Standard Time "
          "(IST). Each result is labelled by severity and relevance."),
        *bullets([
            "<b>One search bar</b> for every source.",
            "<b>Seven sources:</b> X and Twitter posts, Reddit, Threads, DuckDuckGo News, BBC, "
            "Reuters and Al Jazeera. Each source can be turned on or off.",
            "<b>Time windows in IST:</b> Past 24 Hours, 7 Days, 10 Days, 30 Days, or Any Time.",
            "<b>Severity:</b> SEVERE, CRITICAL, WARNING or INFO. A bare word such as \"war\" does "
            "not trigger a high label on its own.",
            "<b>Relevance:</b> high, possible or low, from a keyword scoring method (BM25).",
            "<b>Full text for X posts</b> where a public source supplies it, with author and "
            "engagement counts.",
            "<b>Click through:</b> results open on the original site in a new tab. The app does not "
            "republish content.",
            "<b>Health panel:</b> server status, source states and policy checks in one place.",
        ]),
        PageBreak(),
    ]


def how_to_use():
    return [
        P("2. How a person uses it", "h1"),
        grid([
            ["Step", "What to do", "What you see"],
            ["1", "Open http://localhost:8000 in a browser", "The search bar, time windows, source toggles and the health badge"],
            ["2", "Choose a time window, for example 7 Days", "The window turns green. The IST badge confirms the time zone"],
            ["3", "Turn sources on or off", "Each source shows its state and a count when it returns items"],
            ["4", "Type a keyword and press search", "Sources report in as they respond. Stop cancels the search"],
            ["5", "Read the result cards", "Source, severity, relevance, the hydrated tag for X posts, engagement, and IST time"],
            ["6", "Click open source", "The original post or article opens in a new tab"],
            ["7", "Check the health panel", "Server version, uptime, policy checks and source states"],
        ], [W * 0.1, W * 0.42, W * 0.48 - 12]),
        Spacer(1, 8),
        shot("01-landing-desktop.png", "Figure 1. The landing page on a desktop screen."),
        shot("03-live-search-no-egress.png",
             "Figure 2. A 7 Day search run without internet access. The app reports zero results, "
             "and each source is paused for the session with no response."),
        shot("02-health-panel.png", "Figure 3. The health panel, with the version, policy checks and source states."),
        shot("04-results-SYNTHETIC-DATA.png",
             "Figure 4. Result cards with SAMPLE DATA, to show the layout. These are not real posts."),
        PageBreak(),
    ]


def install():
    return [
        P("3. How to run it", "h1"),
        P("You need Python 3.11 or newer and Node.js 18 or newer."),
        glass([
            P("<b>Steps</b>", "h2"),
            P("1. Unzip TweetXFind-v1.0.0-source.zip and open a terminal in the folder.", "body"),
            P("2. Create a virtual environment and activate it:", "body"),
            P("python3 -m venv .venv", "code"),
            P("source .venv/bin/activate        (Windows: .venv\\Scripts\\activate)", "code"),
            P("3. Install the Python packages:", "body"),
            P('pip install -e ".[dev]"', "code"),
            P("4. Build the interface:", "body"),
            P("cd frontend && npm install && npm run build && cd ..", "code"),
            P("5. Start the server:", "body"),
            P("python -m tweetxfind.cli serve --port 8000", "code"),
            P("6. Open http://localhost:8000 in a browser.", "body"),
        ]),
        Spacer(1, 6),
        P("<b>Command line:</b> python -m tweetxfind.cli search \"water supply\" --window 7d "
          "--depth 50, and python -m tweetxfind.cli health.", "small"),
        P("<b>Settings:</b> copy .env.example to .env to change the port, data folder or depth "
          "limits. No keys or passwords are needed.", "small"),
        PageBreak(),
    ]


def quality():
    return [
        P("4. Build checks", "h1"),
        grid([
            ["Check", "Result"],
            ["Automated test suite (pytest)", "155 tests pass. Network calls are replaced by stubs."],
            ["Zero key policy audit (scripts/audit_zero_api.py)", "49 files scanned, 0 forbidden pattern hits."],
            ["Interface type check and production build", "Strict TypeScript and Vite build succeed."],
            ["Server, health and source registry", "Starts and responds. All seven sources declare that they need no key."],
            ["Streaming results (SSE)", "Status, result, done and closing frames are sent in order."],
            ["Result times", "Shown in IST (Asia/Kolkata), for example 18 Dec, 10:20 am IST."],
            ["Interface captures", "Screenshots and the 4K walkthrough are captured from the running app."],
        ], [W * 0.42, W * 0.58 - 12]),
        Spacer(1, 8),
        P("<b>Architecture</b>", "h2"),
        P("One Python process serves the API, a feed cache and the web interface. Each search fans "
          "out to the enabled sources. Results from all sources enter one queue in arrival order. "
          "Each result is scored, logged, and streamed to the browser."),
        *bullets([
            "<b>Interface:</b> React 18, TypeScript, Vite. Search bar, windows, toggles, cards, health panel.",
            "<b>Server:</b> FastAPI and uvicorn. Endpoints for streaming search, JSON search, health, sources, statistics and breaker reset.",
            "<b>X pipeline:</b> find candidate posts, read the time from each post ID to keep only the window, then fetch full text in batches of five through four tiers.",
            "<b>Safety:</b> a circuit breaker per source. Two challenges or three errors pause the source for the session. Rate and concurrency limits apply.",
            "<b>Storage:</b> SQLite in WAL mode, with a 20 minute cache for full text, a result log and a search log.",
            "<b>Time:</b> all windows and displayed times use IST (UTC+05:30).",
        ]),
        PageBreak(),
    ]


def terms():
    return [
        P("5. Terms and policy design", "h1"),
        P("The application is built around three rules. It uses no API keys and no logins, so it "
          "holds no credentials and stores no session cookies. It does not solve CAPTCHAs or get "
          "around challenges: a source that presents one is paused for the session. It links to "
          "the original site and does not republish content. The policy audit fails the build if "
          "any keyed dependency is added."),
        P("Each source keeps its own terms of service and its own rules for automated access. "
          "Those terms govern how a source's content may be used, and they are separate from the "
          "design rules above."),
        P("The app runs on the user's own computer. Anyone who sets it up for other people takes on "
          "the responsibility for how it is hosted and used."),
    ]


def build():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(OUT), pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=20 * mm, bottomMargin=20 * mm,
        title="TweetXFind Product Report", author="TweetXFind",
        subject="What it does, how to use it, how to run it",
    )
    story = []
    for part in (cover(), overview(), how_to_use(), install(), quality(), terms()):
        story.extend(part)
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    build()
