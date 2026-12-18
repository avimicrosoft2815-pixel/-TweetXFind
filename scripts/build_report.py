#!/usr/bin/env python3
"""Build the TweetXFind report PDF (black and gold glass theme).

Output: docs/report/TweetXFind-Report.pdf
Requires: reportlab (pip install reportlab)
Screenshots: docs/report/screenshots/*.png (captured from the running app)
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "report" / "TweetXFind-Report.pdf"
SHOTS = ROOT / "docs" / "report" / "screenshots"

BLACK = colors.HexColor("#050505")
GOLD = colors.HexColor("#D4AF37")
GOLD_HI = colors.HexColor("#F5D27A")
GOLD_LO = colors.HexColor("#7A5C17")
TEXT = colors.HexColor("#EDE6D0")
MUTED = colors.HexColor("#A89B78")
SOFT_RED = colors.HexColor("#C98A6A")

PAGE_W, PAGE_H = A4
MARGIN = 18 * mm
W = PAGE_W - 2 * MARGIN


def _lerp(c1, c2, t):
    return colors.Color(
        c1.red + (c2.red - c1.red) * t,
        c1.green + (c2.green - c1.green) * t,
        c1.blue + (c2.blue - c1.blue) * t,
    )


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
    c.drawString(MARGIN, 9 * mm, "TweetXFind  |  Product and Verification Report  |  v1.0.0")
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
    "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=8.6, leading=11.8,
                           textColor=TEXT),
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
        ("LEFTPADDING", (0, 0), (-1, -1), pad),
        ("RIGHTPADDING", (0, 0), (-1, -1), pad),
        ("TOPPADDING", (0, 0), (-1, -1), pad),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
    ]))
    return inner


def grid(rows, col_widths):
    data = [[Paragraph(str(c), S["cellh"] if r == 0 else S["cell"]) for c in row]
            for r, row in enumerate(rows)]
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.Color(0.83, 0.69, 0.22, 0.25)),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("BACKGROUND", (0, 0), (-1, 0), GOLD),
        ("BACKGROUND", (0, 1), (-1, -1), colors.Color(1, 1, 1, 0.035)),
    ]))
    return t


def tag(s):
    if s.startswith("VERIFIED"):
        return f'<font color="#F5D27A"><b>{s}</b></font>'
    return f'<font color="#C98A6A"><b>{s}</b></font>'


def shot(name, caption, max_h=110 * mm):
    img = Image(str(SHOTS / name))
    ratio = img.imageHeight / img.imageWidth
    w = min(W * 0.62, max_h / ratio)
    img.drawWidth, img.drawHeight = w, w * ratio
    return KeepTogether([img, Spacer(1, 2), P(caption, "small"), Spacer(1, 6)])


# ------------------------------------------------------------------ content
def cover():
    return [
        Spacer(1, 34 * mm),
        P("TweetXFind", "title"),
        P("Keyword search across the open web, with no account and no API key.", "subtitle"),
        P("Product guide, architecture, verification status and jurisdiction notes.", "subtitle"),
        Spacer(1, 10 * mm),
        glass([
            P("<b>How to read this report</b>", "h2"),
            P("Every claim is tagged as <b>VERIFIED</b> or <b>NOT VERIFIED</b>. VERIFIED means a "
              "check was run and passed in the build environment. NOT VERIFIED means it was not "
              "run, usually because the build environment has no internet access. Section 8 lists "
              "what must still be checked before a public release.", "body"),
        ]),
        PageBreak(),
    ]


def summary():
    return [
        P("1. Summary", "h1"),
        P("TweetXFind is a local search application. You type a keyword and the app looks for "
          "matching posts and articles across seven public sources. Results arrive as they are "
          "found, can be limited to a time window in India Standard Time (IST), and are labelled "
          "by severity and relevance. The app does not ask for an API key, a login, a session "
          "cookie or a CAPTCHA solution. When a source presents a challenge, the app stops using "
          "that source for the rest of the session."),
        P("The application runs as one local server with a web interface. It is packaged with "
          "source code, tests, a build script, and this report."),
        glass([
            P("<b>Status at a glance</b>", "h2"),
            grid([
                ["Check", "Status", "Evidence"],
                ["Automated tests", tag("VERIFIED"), "155 tests pass. Network calls are replaced by stubs."],
                ["Zero key policy audit", tag("VERIFIED"), "49 files scanned, 0 forbidden pattern hits."],
                ["Frontend type check and build", tag("VERIFIED"), "Strict TypeScript and production build succeed."],
                ["Server, health and channel registry", tag("VERIFIED"), "Starts, responds, and lists seven zero key channels."],
                ["Streaming results (SSE)", tag("VERIFIED"), "Status, result, done and closing frames observed."],
                ["Real browser screenshots", tag("VERIFIED"), "Captured from the running app (Section 3)."],
                ["Display in IST", tag("VERIFIED"), "Result times show IST after the fix in this release."],
                ["Card icons and status wording", tag("VERIFIED"), "Plain text labels replace glyphs that rendered as boxes."],
                ["Live retrieval from X, Reddit, Threads and news", tag("NOT VERIFIED"), "The build environment has no internet access."],
                ["Benchmark against other tools", tag("NOT VERIFIED"), "Needs live access to every tool on the same queries."],
                ["Legal review", tag("NOT VERIFIED"), "Needs counsel. Section 7 lists the questions."],
                ["Real user testing", tag("NOT VERIFIED"), "No outside users have tested the app yet."],
            ], [W * 0.36, W * 0.2, W * 0.44 - 26]),
        ]),
        PageBreak(),
    ]


def features():
    return [
        P("2. What the app does", "h1"),
        *bullets([
            "<b>One search bar.</b> Type a keyword or phrase. Press search or Enter.",
            "<b>Seven sources at once:</b> X and Twitter posts, Reddit, Threads, DuckDuckGo News, "
            "BBC, Reuters and Al Jazeera. Each source can be switched on or off.",
            "<b>Streaming.</b> Results appear in the order they arrive. A slow source does not "
            "hold back the others.",
            "<b>Time windows in IST:</b> Past 24 Hours, 7 Days, 10 Days, 30 Days, or Any Time. "
            "Posts outside the window are dropped before the app fetches their full text.",
            "<b>Severity labels:</b> SEVERE, CRITICAL, WARNING or INFO. A bare word such as "
            "\"war\" alone does not trigger a high label.",
            "<b>Relevance labels:</b> high, possible or low, based on a keyword scoring method "
            "called BM25.",
            "<b>Full text for X posts</b> where a public tier can supply it. Hydrated posts show "
            "the author, text and engagement counts.",
            "<b>Click through only.</b> Opening a result takes you to the original site in a new "
            "tab. The app does not republish content.",
            "<b>Health panel.</b> Shows whether the server is running, which sources are switched "
            "off, and the policy checks.",
        ]),
        PageBreak(),
    ]


def how_to_use():
    return [
        P("3. How a person uses it", "h1"),
        P("The steps below follow the real interface. The screenshots come from the running "
          "application in a headless browser. In the build environment there was no internet "
          "access, so the live results panel shows the empty state that a user sees when no "
          "source responds. The result cards in Figure 4 use clearly marked sample data to show "
          "the layout only. They are not real posts."),
        grid([
            ["Step", "What to do", "What you see"],
            ["1", "Open the app in a browser at http://localhost:8000", "Search bar, time window buttons, source toggles, and an OK health badge"],
            ["2", "Choose a window, for example 7 Days", "The selected window turns green. The IST badge confirms the time zone"],
            ["3", "Type a keyword and press search", "Each source lights up as it starts and shows a count when it returns items"],
            ["4", "Read the cards as they appear", "Source badge, severity, relevance, the hydrated tag for X posts, engagement, and IST time"],
            ["5", "Click open source", "The original post or article opens in a new tab"],
            ["6", "Press stop or change the keyword", "The stream closes cleanly. A new search starts fresh"],
        ], [W * 0.1, W * 0.42, W * 0.48 - 12]),
        Spacer(1, 8),
        shot("01-landing-desktop.png", "Figure 1. Landing page on a desktop screen. Real capture."),
        shot("03-live-search-no-egress.png",
             "Figure 2. A search with a 7 Day window in the build environment, which has no "
             "internet access. The app returns zero results and reports the affected sources. "
             "This is the honest empty state. Real capture."),
        shot("02-health-panel.png", "Figure 3. Health panel showing version, policy checks and breaker states. Real capture."),
        shot("04-results-SYNTHETIC-DATA.png",
             "Figure 4. Result card layout using SAMPLE DATA injected into the page. The posts "
             "are not real. The screenshot shows how cards look with content."),
        shot("05-landing-mobile.png", "Figure 5. Landing page on a phone-sized screen. Real capture.", max_h=120 * mm),
        PageBreak(),
    ]


def install():
    return [
        P("4. How to install and run it", "h1"),
        P("These steps assume a Windows, macOS or Linux computer with Python 3.11 or newer and "
          "Node.js 18 or newer. Use a virtual environment so the packages stay separate from "
          "the rest of the system."),
        glass([
            P("<b>Step by step</b>", "h2"),
            P("1. Get the source. Unzip TweetXFind-v1.0.0-source.zip into a folder, for example "
              "TweetXFind.", "body"),
            P("2. Open a terminal in that folder and create a virtual environment:", "body"),
            P("python3 -m venv .venv", "code"),
            P("source .venv/bin/activate        (on Windows: .venv\\Scripts\\activate)", "code"),
            P("3. Install the Python packages:", "body"),
            P('pip install -e ".[dev]"', "code"),
            P("4. Build the web interface:", "body"),
            P("cd frontend && npm install && npm run build && cd ..", "code"),
            P("5. Start the server:", "body"),
            P("python -m tweetxfind.cli serve --port 8000", "code"),
            P("6. Open http://localhost:8000 in a browser.", "body"),
            P("7. To check that everything works, run the tests and the policy audit in a second "
              "terminal:", "body"),
            P("python -m pytest tests/", "code"),
            P("python scripts/audit_zero_api.py", "code"),
            P("Expected results: 155 tests pass and the audit reports 0 hits.", "small"),
        ]),
        Spacer(1, 6),
        P("<b>Command line use:</b> python -m tweetxfind.cli search \"water supply\" --window 7d "
          "--depth 50, and python -m tweetxfind.cli health.", "small"),
        P("<b>Makefile shortcuts</b> if you have make: make test, make audit, make build, make run.", "small"),
        P("<b>Settings:</b> copy .env.example to .env to change the port, data folder or depth "
          "limits. No keys or passwords are needed.", "small"),
        PageBreak(),
    ]


def architecture():
    layers = [
        ["Layer", "What it does", "Where it lives"],
        ["Web interface", "Search bar, time windows, source toggles, streaming result cards, health panel. React 18, TypeScript and Vite", "frontend/src"],
        ["Server interface", "Search as a stream (SSE) and as JSON, health, source list, statistics, breaker reset, and the web app. FastAPI and uvicorn", "tweetxfind/server.py, cli.py"],
        ["Search coordinator", "Runs enabled sources in parallel, merges results in arrival order, scores each one, removes duplicates", "tweetxfind/stream.py"],
        ["Sources", "Seven zero key sources. X is handled in three stages. Others use news search or direct feeds", "tweetxfind/channels"],
        ["X pipeline", "Stage 1 finds candidate posts through independent search backends. Stage 2 reads the timestamp from the post ID and drops posts outside the window. Stage 3 fetches full text in batches of five, trying four tiers in order", "channels/x_twitter.py, hydration.py, snowflake.py"],
        ["Feed layer", "A polite HTTP client with rotating browser identifiers and delays, a feed cache that makes one fetch per feed, and a worker that recovers from errors", "tweetxfind/mounting"],
        ["Safety", "Per source circuit breakers, rate limits, and concurrency limits. Empty results are not counted as failures", "circuit.py, ratelimit.py, engines.py"],
        ["Scoring", "Severity with false positive guards, and BM25 relevance over the arrival order", "severity.py, bm25.py, query.py"],
        ["Storage", "SQLite in WAL mode. A 20 minute cache for full text, a result log, and a search log", "store.py"],
        ["Time", "All windows use IST (UTC+05:30). Results are displayed in IST", "timeutil.py"],
        ["Quality gates", "155 tests, a zero key policy audit, type checks, and a CI workflow", "tests, scripts, .github"],
    ]
    return [
        P("5. Architecture", "h1"),
        P("One Python process serves the API, the feed cache and the web interface. A search "
          "fans out to the enabled sources. Each source sends results into one queue in the order "
          "they arrive. The coordinator scores each result and streams it to the browser."),
        glass([
            P("<b>Request path</b>", "h2"),
            P("Browser search  →  /api/search/stream  →  coordinator  →  parallel sources  →  "
              "arrival order queue  →  severity, relevance and log  →  streamed results, then a "
              "done message and a closing comment.", "body"),
        ]),
        Spacer(1, 8),
        grid(layers, [W * 0.18, W * 0.52, W * 0.30 - 12]),
        Spacer(1, 6),
        P("<b>Stack:</b> Python 3.11, FastAPI, uvicorn, httpx, ddgs 9.16.1, pydantic, SQLite. "
          "React 18, TypeScript, Vite. pytest. GitHub Actions for continuous integration.", "small"),
        PageBreak(),
    ]


def differences():
    return [
        P("6. How it differs from earlier work", "h1"),
        P("Earlier attempts used approaches that this project rules out. They are not part of "
          "TweetXFind. The differences are in the rules and the design, and they are not a claim "
          "of more results."),
        grid([
            ["Area", "Earlier approach", "TweetXFind 1.0.0"],
            ["Credentials", "Keys, cookies or tokens", "None. Every source is marked as needing no key, and the audit fails the build if that changes"],
            ["Blocked sources", "Retry or work around", "Circuit breaker. Two challenges or three errors switch the source off for the session"],
            ["Result delivery", "Wait for everything", "Results stream in arrival order, so early results show while slower sources run"],
            ["Time filter", "Loose or local time", "Strict IST windows with IST display"],
            ["Triage", "Raw list", "Severity levels and relevance tiers"],
            ["Content handling", "Copy on search", "Click through only. Full text is cached for 20 minutes and nothing is republished"],
            ["Quality control", "Manual checks", "155 automated tests, a policy audit, type checks and CI"],
        ], [W * 0.2, W * 0.3, W * 0.5 - 12]),
        Spacer(1, 6),
        P("<b>Limit to keep in mind:</b> X's own search is far more complete than this app. "
          "Expect fewer X posts, and expect some sources to return nothing for a given keyword. "
          "The earlier estimate for hydrated X posts under these rules is roughly six to seven "
          "per day. The advantage is that the app works without an account and within a stated "
          "policy. It is not a claim of better results."),
        PageBreak(),
    ]


def jurisdiction():
    return [
        P("7. Jurisdiction and terms", "h1"),
        glass([
            P("<b>This section is not legal advice.</b>", "h2"),
            P("It lists the questions a lawyer should answer before the app is offered to other "
              "people. No lawyer has reviewed this project. Nothing here says the app is lawful "
              "or unlawful in any place.", "body"),
        ]),
        Spacer(1, 8),
        P("<b>Where the law applies.</b> The app is written and tested in India, and the first "
          "user is based in Jaipur, Rajasthan. Laws can apply where the user is, where the server "
          "runs, and where the source sites are based. The points below start with India and "
          "then cover the sources."),
        grid([
            ["Topic", "Why it matters", "What to check"],
            ["Information Technology Act, 2000 and its rules (India)", "Covers computer access, data handling and intermediary duties", "Whether a local tool used by one person falls under any duty, and what changes if it is hosted for others"],
            ["Digital Personal Data Protection Act, 2023 (India)", "Covers personal data such as names, handles and profile pictures", "Purpose limits, retention, notices, and what the cache keeps for 20 minutes"],
            ["X terms of service and developer terms", "X restricts automated access and data collection without permission. Its governing law clause decides which courts apply", "The current terms, the governing law clause, and whether the use is allowed without a licence"],
            ["robots.txt on each source", "The project briefing records that X blocks most crawlers, with exceptions for major search engines", "Whether using search engine results and public feeds is acceptable, and under which conditions"],
            ["News sites (BBC, Reuters, Al Jazeera)", "Their feeds are public, but their terms still govern reuse", "Permitted reuse of headlines and links, and whether the app shows more than headlines"],
            ["Copyright", "Post text and article text belong to their authors and publishers", "Whether showing short excerpts with links is within fair dealing rules in each place"],
        ], [W * 0.27, W * 0.37, W * 0.36 - 12]),
        Spacer(1, 6),
        P("<b>What the design does for compliance.</b> The app does not use keys, logins, "
          "session cookies or CAPTCHA solving. It stops using a source that presents a challenge. "
          "It links to the original site and does not republish content. These choices reduce "
          "risk. They do not decide whether any use is allowed."),
        P("<b>Recommendation.</b> Keep the app as a personal and research tool until counsel has "
          "reviewed the points above. Do not offer it commercially or as a hosted service before "
          "that review.", "body"),
        PageBreak(),
    ]


def limits():
    return [
        P("8. Known limits and open work", "h1"),
        P("<b>Known limits in 1.0.0</b>", "h2"),
        *bullets([
            "Live results have not been measured. Expect uneven results across sources.",
            "X full text depends on public tiers that can change or stop without notice.",
            "Engagement labels are plain words (likes, reposts, replies, views), so they display "
            "on any system font.",
            "With no internet, the status line reads 'paused this session' and explains that no "
            "response or challenge was detected.",
            "The app runs as one local process and has not been load tested.",
            "The interface uses a green accent colour. A gold and black theme is not applied to the app itself.",
        ]),
        P("<b>Open work before a public release</b>", "h2"),
        grid([
            ["#", "Item", "Who"],
            ["1", "Run the live probes on a machine with internet access and record the results", "Engineering"],
            ["2", "Run the benchmark plan on the same queries as other tools, with dates", "Engineering"],
            ["3", "Legal review of the points in Section 7", "Counsel"],
            ["4", "Live check of the paused-source wording on a machine with internet access", "Engineering"],
            ["5", "Load and soak test of the streaming endpoint", "Engineering"],
            ["6", "Testing on other browsers and on phones", "Engineering"],
            ["7", "User testing with consenting researchers and a written summary", "Product"],
        ], [W * 0.07, W * 0.71, W * 0.22 - 12]),
    ]


def build():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(OUT), pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN, topMargin=20 * mm, bottomMargin=20 * mm,
        title="TweetXFind Product and Verification Report",
        author="TweetXFind",
        subject="Product guide, architecture, verification status and jurisdiction notes",
    )
    story = []
    for part in (cover(), summary(), features(), how_to_use(), install(), architecture(),
                 differences(), jurisdiction(), limits()):
        story.extend(part)
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    build()
