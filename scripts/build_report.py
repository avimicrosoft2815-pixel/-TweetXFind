#!/usr/bin/env python3
"""Build the TweetXFind engineering report (black + gold glass theme).

Output: docs/report/TweetXFind-Report.pdf
Requires: reportlab (pip install reportlab)

Every factual claim in the report is tied to a check that exists in the repo
(tests, audit script, build). Items that were NOT verified are labelled as such.
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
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

BLACK = colors.HexColor("#050505")
INK = colors.HexColor("#0B0B0C")
GOLD = colors.HexColor("#D4AF37")
GOLD_HI = colors.HexColor("#F5D27A")
GOLD_LO = colors.HexColor("#7A5C17")
TEXT = colors.HexColor("#EDE6D0")
MUTED = colors.HexColor("#A89B78")
RED_SOFT = colors.HexColor("#C98A6A")

PAGE_W, PAGE_H = A4
MARGIN = 18 * mm


def _lerp(c1, c2, t):
    return colors.Color(
        c1.red + (c2.red - c1.red) * t,
        c1.green + (c2.green - c1.green) * t,
        c1.blue + (c2.blue - c1.blue) * t,
    )


def draw_gold_gradient_band(c, x, y, w, h, c1=GOLD_LO, c2=GOLD_HI, steps=48):
    """Vertical gradient built from thin strips (portable across reportlab builds)."""
    strip = h / steps
    for i in range(steps):
        c.setFillColor(_lerp(c1, c2, i / (steps - 1)))
        c.rect(x, y + i * strip, w, strip + 0.5, stroke=0, fill=1)


def on_page(c, doc):
    c.saveState()
    # Black base
    c.setFillColor(BLACK)
    c.rect(0, 0, PAGE_W, PAGE_H, stroke=0, fill=1)
    # Soft gold glow (layered translucent discs = glass light)
    for r, a in ((260, 0.035), (190, 0.03), (120, 0.03)):
        c.setFillColor(colors.Color(0.83, 0.69, 0.22, a))
        c.circle(PAGE_W * 0.85, PAGE_H * 0.95, r * mm / 2.2, stroke=0, fill=1)
    c.setFillColor(colors.Color(0.83, 0.69, 0.22, 0.025))
    c.circle(PAGE_W * 0.05, PAGE_H * 0.08, 90 * mm, stroke=0, fill=1)
    # Top gold rule (gradient)
    draw_gold_gradient_band(c, MARGIN, PAGE_H - 12 * mm, PAGE_W - 2 * MARGIN, 0.8 * mm)
    # Footer
    c.setStrokeColor(colors.Color(0.83, 0.69, 0.22, 0.35))
    c.setLineWidth(0.5)
    c.line(MARGIN, 14 * mm, PAGE_W - MARGIN, 14 * mm)
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 7.5)
    c.drawString(MARGIN, 9 * mm, "TweetXFind  |  Engineering & Verification Report  |  v1.0.0")
    c.drawRightString(PAGE_W - MARGIN, 9 * mm, f"page {doc.page}")
    c.restoreState()


# ---------------------------------------------------------------- styles
S = {
    "title": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=34, leading=40,
                            textColor=GOLD_HI, alignment=0, spaceAfter=6),
    "subtitle": ParagraphStyle("subtitle", fontName="Helvetica", fontSize=13, leading=18,
                               textColor=TEXT, spaceAfter=4),
    "h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=19, leading=24,
                         textColor=GOLD_HI, spacebefore=6, spaceAfter=8),
    "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12, leading=16,
                         textColor=GOLD, spaceBefore=8, spaceAfter=4),
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=9.6, leading=14.2,
                           textColor=TEXT, spaceAfter=6),
    "small": ParagraphStyle("small", fontName="Helvetica", fontSize=8.2, leading=11.2,
                            textColor=MUTED),
    "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=8.6, leading=11.8,
                           textColor=TEXT),
    "cellh": ParagraphStyle("cellh", fontName="Helvetica-Bold", fontSize=8.6, leading=11.8,
                            textColor=BLACK),
    "bullet": ParagraphStyle("bullet", fontName="Helvetica", fontSize=9.4, leading=13.6,
                             textColor=TEXT, leftIndent=12, bulletIndent=2, spaceAfter=3),
}


def P(text, style="body"):
    return Paragraph(text, S[style])


def bullets(items):
    return [Paragraph(i, S["bullet"], bulletText="•") for i in items]


def glass_card(flowables, width=PAGE_W - 2 * MARGIN, pad=10):
    """Frosted-glass panel: translucent fill + gold hairline border."""
    inner = Table([[flowables]], colWidths=[width - 2 * pad])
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


def grid(rows, col_widths, header=True):
    data = [[Paragraph(str(c), S["cellh"] if (header and r == 0) else S["cell"])
             for c in row] for r, row in enumerate(rows)]
    t = Table(data, colWidths=col_widths, repeatRows=1 if header else 0)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.Color(0.83, 0.69, 0.22, 0.25)),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), GOLD),
                  ("TEXTCOLOR", (0, 0), (-1, 0), BLACK)]
    style += [("BACKGROUND", (0, 1), (-1, -1), colors.Color(1, 1, 1, 0.035))]
    t.setStyle(TableStyle(style))
    return t


W = PAGE_W - 2 * MARGIN


def status_tag(s):
    if s.startswith("VERIFIED"):
        return f'<font color="#F5D27A"><b>{s}</b></font>'
    return f'<font color="#C98A6A"><b>{s}</b></font>'


# ---------------------------------------------------------------- content
def cover():
    story = [Spacer(1, 38 * mm), P("TweetXFind", "title"),
             P("Zero-key open-web keyword search.", "subtitle"),
             P("Architecture, verification status, compliance position and user journey.", "subtitle"),
             Spacer(1, 10 * mm)]
    story.append(glass_card([
        P("<b>Read this first</b>", "h2"),
        P("This report separates what has been <b>verified in the build sandbox</b> from what "
          "has <b>not</b> been verified. The sandbox has no outbound internet access to X, Reddit, "
          "Threads or news sites, and its browser could not be downloaded, so there are no live "
          "retrieval results, no real-browser screenshots and no benchmark against other tools in "
          "this document. Those items are listed as open work in Section 8. Compliance is "
          "addressed in Section 5 as a risk assessment, not as a legal opinion.", "body"),
    ]))
    story.append(PageBreak())
    return story


def summary():
    return [
        P("1. Executive summary", "h1"),
        P("TweetXFind is a local Python server with a React interface. A user types a keyword and "
          "gets matching posts and articles from seven channels, streamed as they arrive, filtered "
          "to strict India Standard Time windows, and labelled by severity and relevance. It uses "
          "no API keys, no logins, no session cookies and no CAPTCHA solving. A source that presents "
          "a challenge is switched off for the session."),
        P("The engineering foundation is in place and passes the automated checks listed below. "
          "Whether it returns useful live results on the open web is still to be proven on a machine "
          "with internet access."),
        glass_card([
            P("<b>Verification at a glance</b>", "h2"),
            grid([
                ["Check", "Status", "Evidence"],
                ["Backend test suite", status_tag("VERIFIED (mocked)"),
                 "155 tests pass; all network calls are replaced by stubs"],
                ["Zero-key source audit", status_tag("VERIFIED"),
                 "48 files scanned, 0 forbidden-pattern hits (scripts/audit_zero_api.py)"],
                ["Frontend typecheck and production build", status_tag("VERIFIED"),
                 "TypeScript strict mode and Vite build both succeed"],
                ["Server boot, health, channel registry", status_tag("VERIFIED"),
                 "All seven channels registered with requires_key = null"],
                ["Streaming framing (SSE)", status_tag("VERIFIED"),
                 "status, done and bye frames observed on a live local request"],
                ["Live retrieval from X, Reddit, Threads, news", status_tag("NOT VERIFIED"),
                 "No outbound internet in the build sandbox"],
                ["Real-browser UI screenshots", status_tag("NOT VERIFIED"),
                 "Browser download blocked by sandbox allowlist"],
                ["Benchmark against other tools", status_tag("NOT VERIFIED"),
                 "Requires live access to both sides on the same queries"],
                ["Legal and terms compliance", status_tag("NOT VERIFIED"),
                 "Requires counsel review; see Section 5"],
                ["Real user testing", status_tag("NOT VERIFIED"),
                 "No users have run the application yet"],
            ], [W * 0.36, W * 0.2, W * 0.44 - 26]),
        ]),
        Spacer(1, 6),
        P("A real defect was found during live local verification: the BBC channel crashed on "
          "every search with a constructor error. It is fixed, and a regression test now runs all "
          "seven channels so this class of error is caught automatically."),
        PageBreak(),
    ]


def differences():
    return [
        P("2. What is different from earlier approaches", "h1"),
        P("Earlier attempts, which the project briefing rejected, relied on approaches that now "
          "are excluded by design. They are not part of TweetXFind:"),
        *bullets([
            "Keyed search and data APIs, which need a key or account and tie usage to an identity.",
            "Cookie, session and guest access-token use against X, which is traceable to the account and "
            "is against the project's policy.",
            "Browser impersonation, which the briefing identifies as blocked by X's policy.",
            "A set of third-party mirror services that had failed or been shut down. They are "
            "not reintroduced.",
        ]),
        P("What TweetXFind changes is the <b>policy and the architecture</b>, not the promise of "
          "more results:"),
        grid([
            ["Area", "Earlier approach", "TweetXFind v1.0.0"],
            ["Credentials", "Keys, cookies or tokens", "None. requires_key is null on every channel and the audit fails on any keyed dependency"],
            ["Blocked sources", "Retry or work around", "Circuit breaker: 2 challenges or 3 errors drop the source for the session"],
            ["Result delivery", "Wait for everything", "Arrival-order streaming over SSE; first results appear while slower channels run"],
            ["Time filter", "Loose or local-time", "Strict IST windows: 24h, 7d, 10d, 30d, Any"],
            ["Triage", "Raw list", "Four severity levels and three relevance tiers (BM25)"],
            ["Content handling", "Ingest on search", "Click-through only. Nothing is stored until the user opens a source"],
            ["Quality control", "Manual", "155 automated tests and a policy audit that run in CI"],
        ], [W * 0.2, W * 0.3, W * 0.5 - 12]),
        Spacer(1, 6),
        P("<b>Honest limit:</b> X's own search is far more complete. TweetXFind will usually return "
          "fewer X posts than X itself, and the briefing estimates roughly 6 to 7 hydrated X posts per "
          "24 hours under these constraints. Its advantage is that it works without an account and "
          "stays inside a stated policy, not that it is more complete."),
        PageBreak(),
    ]


def architecture():
    layers = [
        ["Layer", "Responsibility", "Modules"],
        ["Interface", "Single search bar, window and channel toggles, streaming result cards, health panel. React 18, TypeScript, Vite; built and served by the Python app",
         "frontend/src/App.tsx, components/*, api.ts (fetch + ReadableStream)"],
        ["API", "Search over SSE and JSON, health, channel registry, stats, breaker reset, static SPA with fallback. FastAPI with uvicorn",
         "server.py, cli.py"],
        ["Orchestration", "Runs enabled channels in parallel, merges output in arrival order, scores each result, dedupes by canonical URL, logs to the ledger",
         "stream.py (SearchRun)"],
        ["Channels", "Seven zero-key channels. X is three-stage; the others are search-vertical or direct feed channels",
         "channels/x_twitter.py, openweb.py, news.py, base.py, __init__.py"],
        ["X pipeline", "Stage 1 discovery across independent search backends. Stage 2 decodes tweet IDs to UTC and drops out-of-window posts before any fetch. Stage 3 hydrates in batches of 5 with a 0.25 s pause through tiers: FxTwitter, X syndication CDN, oEmbed, snippet",
         "channels/x_twitter.py, hydration.py, snowflake.py"],
        ["Mounting (feeds)", "Stealth HTTP client with a user-agent pool and warm-up, behavioral delay prober, singleton feed coordinator (one lock-deduplicated fetch per feed), self-healing stream worker",
         "mounting/stealth_client.py, behavioral_prober.py, coordinator.py, telemetry_ingress.py, stream_mounter.py"],
        ["Resilience", "Per-backend circuit breakers, token-bucket rate limiting, per-backend semaphores. Empty results never count as failures",
         "circuit.py, ratelimit.py, engines.py"],
        ["Scoring", "Severity: four levels with false-positive guards. Relevance: BM25 (k1 1.2, b 0.75) over the running arrival-order corpus",
         "severity.py, bm25.py, query.py"],
        ["Storage", "SQLite in WAL mode: hydration cache with a 20-minute TTL, result ledger, search log",
         "store.py"],
        ["Time", "All windows in IST (UTC+05:30); naive datetimes treated as IST",
         "timeutil.py"],
        ["Health and policy", "Side-effect-free health report: requires_key audit, zero-key policy, breaker states, store and coordinator status",
         "health.py, scripts/audit_zero_api.py"],
    ]
    return [
        P("3. Architecture", "h1"),
        P("One Python process runs the API, the feed coordinator and the static interface. A search "
          "fans out to the enabled channels, and each channel reports results into a single "
          "arrival-order queue. The orchestrator scores each result and streams it to the browser."),
        glass_card([
            P("<b>Request path</b>", "h2"),
            P("Browser query  →  <b>/api/search/stream</b>  →  SearchRun  →  parallel channel tasks  →  "
              "arrival-order queue  →  severity + BM25 + ledger  →  SSE frames "
              "(status, result, done, then a closing comment)", "body"),
        ]),
        Spacer(1, 8),
        grid(layers, [W * 0.17, W * 0.5, W * 0.33 - 12]),
        Spacer(1, 8),
        P("<b>Endpoints:</b> /api/search/stream, /api/search, /api/health, /api/channels, /api/stats, "
          "POST /api/breakers/reset, and / for the interface.", "small"),
        P("<b>Stream contract:</b> events status, result, done and error. Headers include "
          "Connection: close and X-Accel-Buffering: no. The stream always ends with a closing comment.", "small"),
        P("<b>Stack:</b> Python 3.11, FastAPI, uvicorn, httpx, ddgs 9.16.1, pydantic, SQLite; "
          "React 18, TypeScript, Vite; pytest; GitHub Actions CI.", "small"),
        PageBreak(),
    ]


def legal():
    return [
        P("4. How the design fits the rules", "h1"),
        P("These design points were built to keep the application away from the methods the "
          "project rules forbid:"),
        *bullets([
            "No API keys, accounts, cookies, session IDs or guest tokens anywhere in the code, enforced by an audit that fails the build.",
            "No CAPTCHA solving or challenge evasion. A detected challenge switches the source off.",
            "No VPN, Tor or container requirement. It is a plain local HTTP server.",
            "Results are opened on the original site in a new tab. The application does not republish content.",
        ]),
        PageBreak(),
    ]


def compliance():
    return [
        P("5. Compliance position", "h1"),
        glass_card([
            P("<b>Not established: a claim that the application is totally legal.</b>", "h2"),
            P("Designing around credentials and challenges reduces risk. It does not decide whether "
              "a given use complies with a site's terms, its robots.txt file, or applicable law. "
              "No counsel has reviewed this project. The points below need that review.", "body"),
        ]),
        Spacer(1, 8),
        grid([
            ["Issue", "Why it matters", "What is needed"],
            ["X terms of service", "X's terms restrict automated access and data collection without permission. Hydration relies on public endpoints that X has not licensed for this use.", "Read the current terms; legal sign-off or a licence before any public offer"],
            ["robots.txt", "The project briefing records that X's robots.txt disallows most crawlers, with exceptions for major search engines.", "Legal decision on whether indirect search-engine retrieval is acceptable"],
            ["Stored post text", "The hydration cache keeps post text for 20 minutes. That is a temporary copy.", "Confirm retention limits and deletion behaviour"],
            ["Third-party endpoints", "Some tiers depend on services outside the project's control. They can change or stop at any time.", "Documented fallback behaviour (already built) and a dependency review"],
            ["Personal data", "Usernames, avatars and engagement counts can be personal data.", "Privacy review; minimise what is stored and shown"],
        ], [W * 0.2, W * 0.5, W * 0.3 - 12]),
        Spacer(1, 6),
        P("Until these items are reviewed, the application should be described as an engineering "
          "prototype for personal and research use, not as a cleared commercial product.", "small"),
        PageBreak(),
    ]


def user_journey():
    steps = [
        ["Step", "What the user does", "What the user sees"],
        ["1. Start", "Runs the server locally and opens localhost:8000", "Search bar, IST window pills, seven channel toggles, health indicator"],
        ["2. Query", "Types a keyword such as a place or event name", "Search button; status dots on each channel as they start"],
        ["3. Window", "Chooses 24h, 7d, 10d, 30d or Any", "Filtered list in IST; out-of-window X posts are never fetched"],
        ["4. Stream", "Watches results arrive", "Cards appear in arrival order with counts and elapsed time"],
        ["5. Triage", "Reads the tags", "Channel badge, severity, relevance, hydrated marker, engagement"],
        ["6. Open", "Clicks open source", "The original post or article opens in a new tab on the original site"],
        ["7. Stop or refine", "Presses stop or changes the keyword", "Stream stops cleanly; a new search starts from scratch"],
    ]
    return [
        P("6. How a real user goes through it", "h1"),
        grid(steps, [W * 0.18, W * 0.38, W * 0.44 - 12]),
        Spacer(1, 8),
        glass_card([
            P("<b>On real Twitter / X</b>", "h2"),
            P("A researcher searches a local topic for the last 24 hours. Seven channels run at once. "
              "News results (BBC, Reuters, Al Jazeera, DDG News) usually come first. Any X posts that the "
              "search backends have indexed follow, and hydrated ones show full text, author and "
              "engagement. The researcher opens the post on X to see replies and context. Expect few "
              "X results compared with X's own search, and expect some channels to return nothing for a "
              "given keyword.", "body"),
        ]),
        Spacer(1, 6),
        P("<b>Screenshots:</b> not included. A real-browser capture was attempted and failed because "
          "the sandbox blocks browser downloads. No image of a person is included either. Capture "
          "screenshots on a machine with internet access and add them to this report.", "small"),
        PageBreak(),
    ]


def benchmark_and_limits():
    return [
        P("7. Benchmark status and known limits", "h1"),
        P("No benchmark against other tools was run, so no claim of superiority is made here. A "
          "fair comparison needs live access to every tool on the same queries, measuring the "
          "following:"),
        *bullets([
            "Time to first result and time to last result, per query and window.",
            "Number of unique, in-window items returned, per channel.",
            "Share of X items that are fully hydrated, and the failure rate per tier.",
            "Error and challenge rate over a sustained run, and behaviour when a source is switched off.",
            "Repeatability: the same query run three times on different days.",
        ]),
        P("<b>Known limits in v1.0.0:</b>"),
        *bullets([
            "Live retrieval has not been measured. Expect uneven results across channels.",
            "X hydration is limited by the public tiers available without an account.",
            "The application is a single local process. It has not been load-tested.",
            "Only one server instance is supported; there is no shared cache across machines.",
            "The browser interface has not been tested on mobile devices or in other browsers.",
        ]),
        PageBreak(),
    ]


def roadmap():
    return [
        P("8. Open work before a public release", "h1"),
        grid([
            ["#", "Item", "Owner needed"],
            ["1", "Run the three live probes (hydration, discovery, mounts) on a machine with internet access and record results", "Engineering"],
            ["2", "Capture real-browser screenshots of every journey step and embed them in this report", "Engineering"],
            ["3", "Run the benchmark plan in Section 7 against named tools, with dates and query sets", "Engineering"],
            ["4", "Legal review of the terms, robots.txt and data-retention points in Section 5", "Counsel"],
            ["5", "Load test and soak test of the streaming endpoint", "Engineering"],
            ["6", "Cross-browser and mobile testing of the interface", "Engineering"],
            ["7", "User testing with real researchers, with consent, and a written feedback summary", "Product"],
        ], [W * 0.06, W * 0.7, W * 0.24 - 12]),
        Spacer(1, 12),
        glass_card([
            P("<b>Build reproducibility</b>", "h2"),
            P("Run <font face='Courier'>make test</font>, <font face='Courier'>make audit</font>, "
              "<font face='Courier'>make typecheck</font> and <font face='Courier'>make build</font>. "
              "Start the app with <font face='Courier'>python -m tweetxfind.cli serve --port 8000</font>. "
              "The report is generated by <font face='Courier'>scripts/build_report.py</font>.", "body"),
        ]),
    ]


def build():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(OUT), pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN, topMargin=20 * mm, bottomMargin=20 * mm,
        title="TweetXFind Engineering & Verification Report",
        author="TweetXFind",
        subject="Architecture, verification status, compliance position, user journey",
    )
    story = []
    for part in (cover(), summary(), differences(), architecture(), legal(),
                 compliance(), user_journey(), benchmark_and_limits(), roadmap()):
        story.extend(part)
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    build()
