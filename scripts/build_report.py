#!/usr/bin/env python3
"""Build the TweetXFind product report v3 (black and gold glass theme).

Output: docs/report/TweetXFind-Report-v3.pdf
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
OUT = ROOT / "docs" / "report" / "TweetXFind-Report-v3.pdf"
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
    c.drawString(MARGIN, 9 * mm, "TweetXFind  |  Product Report v3")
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


def shot(name, caption, max_h=82 * mm):
    img = Image(str(SHOTS / name))
    ratio = img.imageHeight / img.imageWidth
    w = min(W * 0.62, max_h / ratio)
    img.drawWidth, img.drawHeight = w, w * ratio
    return KeepTogether([img, Spacer(1, 2), P(caption, "small"), Spacer(1, 6)])


def cover():
    return [
        Spacer(1, 30 * mm),
        P("TweetXFind", "title"),
        P("Keyword search across public sources with age buckets, watch mode, and a full methodology record.", "subtitle"),
        P("Product report v3: before and after, research, decisions, verification, limits, roadmap.", "subtitle"),
        Spacer(1, 10 * mm),
        glass([
            P("<b>What this report covers</b>", "h2"),
            P("The state of the product before the current change set, the research that shaped it, "
              "every decision and the reason for it, the exact code and documentation that changed, "
              "the checks that were run, the limits that remain, and the depth of the next step. "
              "Every change is traced to a commit and a file in the appendix.", "body"),
            P("<b>Scope line</b>", "h2"),
            P("TweetXFind uses only public, zero key sources. It does not provide complete keyword "
              "coverage of any platform, and it does not return results in real time. The limits are "
              "stated in section 9.", "body"),
        ]),
        PageBreak(),
    ]


def summary():
    return [
        P("Executive summary", "h1"),
        P("TweetXFind is a local keyword search tool. It asks several public sources for posts and "
          "articles that match a keyword, streams the matches to the page, and labels each match with "
          "its publication time in India Standard Time. This report describes the release that adds "
          "three things to the earlier build: a wider set of time windows, age buckets that show how "
          "old the matches are, and a watch mode that rechecks a keyword and adds only new matches."),
        P("A request for complete, real time coverage of every post on a keyword was reviewed in detail. "
          "The research found that complete coverage requires the paid official platform API, which "
          "the project does not use under the zero key constraint. The methodology in this release "
          "therefore stays inside zero key public sources and says so on screen and in the record."),
        glass([
            P("<b>At a glance</b>", "h2"),
            grid([
                ["Area", "Before (main at db4b114)", "After (main at 6410a27)"],
                ["Time windows", "24h, 7d, 10d, 30d, any", "24h, 48h, 72h, 7d, 10d, 30d, any"],
                ["Age information", "Result time only", "Seven age buckets with counts in every search"],
                ["Rechecking", "Manual, one search at a time", "Watch mode every 2 minutes, adds only new results"],
                ["Methodology record", "Not in the repository", "docs/methodology/ZERO-KEY-COVERAGE.md"],
                ["Automated tests", "155 passing", "170 passing"],
                ["Frontend checks", "Build passing", "Type check and build passing"],
            ], [W * 0.22, W * 0.36, W * 0.36]),
        ]),
        PageBreak(),
    ]


def starting_point():
    return [
        P("1. Starting point: the product before this change", "h1"),
        P("Before this change set, TweetXFind version 1.0.0 was on main. It offered a search bar, a "
          "window selector with five choices, a channel panel that showed the state of each source, a "
          "health panel, and result cards with publication times in India Standard Time. Results streamed "
          "over server sent events. A cache held results for 20 minutes. Searches were logged locally."),
        P("The limits of that starting point were clear:"),
        *bullets([
            "The shortest window was 24 hours and there was no 48 hour or 72 hour option, so a user could "
            "not separate the most recent days.",
            "The completion event carried totals but no breakdown by age, so the interface could not show "
            "how old the matches were.",
            "A keyword had to be searched again by hand to see anything new.",
            "The decisions behind the design were held in conversation and in a briefing, not in a document "
            "that a reviewer could read in the repository.",
        ]),
        P("Those four gaps define the scope of this change set. Nothing in the change set alters the "
          "policy that the product uses no keys, no logins, no CAPTCHA bypass, and no VPN, Tor, or Docker."),
        PageBreak(),
    ]


def requirements():
    return [
        P("2. The request, broken into requirements", "h1"),
        P("The request that started this work asked for every public post containing a chosen name in a "
          "chosen region over one week, split into age segments, with live results that include posts with "
          "zero views and zero followers. Each part was checked against what a zero key tool can do."),
        grid([
            ["Requirement as asked", "Can a zero key tool meet it?", "What this release does"],
            ["Every post containing the keyword", "No. Zero key sources are partial indexes of public pages, "
             "and complete coverage is available only from the paid official API.",
             "States the limit on screen and in the methodology. Does not claim completeness."],
            ["Live results, every second", "No. Sources index with delay and rate limits.",
             "Watch mode rechecks every 2 minutes and adds only new results."],
            ["Age segments: 24, 48, 72 hours, up to 7 days", "Yes, when the source exposes publication times.",
             "Windows of 24, 48, 72 hours and 7 days, plus age buckets in every search."],
            ["Zero view and zero follower posts", "Only when a public source exposes them.",
             "Engagement is shown only when a source provides it. No number is invented."],
            ["Regional selection", "Partial. Depends on the source and on language and place tags.",
             "Not added in this release. Listed as a next step in section 10."],
            ["Recheck adds only new results", "Yes, using a stable identifier per result.",
             "Results are keyed by canonical link and never repeated in a session."],
        ], [W * 0.27, W * 0.37, W * 0.36]),
        PageBreak(),
    ]


def research():
    return [
        P("3. Research performed", "h1"),
        P("The research combined three kinds of evidence: public documentation about the official API, "
          "a survey of tools that search public posts without a key, and a direct test of what the build "
          "environment can reach. Each item below states its source type. Secondary summaries are "
          "marked as summaries and were not treated as primary text."),
        grid([
            ["Topic", "Source type", "What it indicated", "How it shaped the design"],
            ["Official search endpoints", "Secondary summaries of the official search documentation",
             "Recent search covers the last 7 days. Full archive search needs a paid or enterprise account. "
             "Results per request and query length are capped.",
             "Full archive search is not used. The 7 day window is the widest the official standard "
             "recent endpoint provides."],
            ["Pricing", "Secondary summaries, dated late 2026",
             "Pay per use reads were reported at about $0.005 per post, with a cap of 3 million reads per "
             "month before enterprise terms apply.",
             "Cost is treated as a decision for the user, with a cost model in section 10."],
            ["Terms of service", "Secondary summary of the terms",
             "Searching or scraping outside published interfaces is prohibited without written consent.",
             "Scraping is excluded from the design."],
            ["Crawler rules", "Published robots file, read through a secondary record",
             "General crawlers are disallowed.", "No crawling of the platform is performed."],
            ["Public search tools", "Pages of five public tools that search posts without a key",
             "Each tool reads a sample of indexed public posts and says so on its own page.",
             "Confirms that a zero key route gives partial results."],
            ["Search engine routes", "Briefing from the earlier build",
             "A site query for the platform worked on the first page of one engine only. Other engines "
             "returned empty or blocked responses.",
             "The existing engine set was kept. No new scraping route was added."],
            ["Reachability from build environment", "Direct connection test in this release",
             "Only the package registries and the code host answered. Search engines, news sites, and the "
             "platform did not.",
             "Live source results were not measured in this build. They must be measured on a machine "
             "with open access."],
        ], [W * 0.17, W * 0.22, W * 0.31, W * 0.30]),
        PageBreak(),
    ]


def literature():
    return [
        P("3a. Literature review", "h1"),
        P("A targeted search of the academic literature found eleven works that bear on keyword search "
          "coverage of social platforms. The summaries below come from abstracts and the excerpts returned by "
          "search. They are not a full reading of each paper, and each one is listed with its venue so that a "
          "reader can go to the original. The table records what each work found and what it changes in this "
          "design."),
        grid([
            ["Work", "Finding", "Effect on this design"],
            ["Tromble, Storz, Stockmann (2017), SSRN 3079927",
             "Keyword search and streaming samples rarely return the full population. Systematic differences "
             "bias findings in most datasets tested. Search returns top content, not all matches.",
             "Coverage is labelled partial. No completeness claim is made."],
            ["Morstatter, Pfeffer, Liu, Carley (2013), ICWSM, arXiv 1306.5204",
             "The streaming sample covered about 43.5 percent of matching Firehose data per day on average. "
             "Coverage fell as matching volume rose. Top hashtag rankings were unreliable.",
             "Volume figures from a source are treated as a lower bound, never as a total."],
            ["Morstatter, Pfeffer, Liu (2014), WWW companion, When is it biased",
             "A 1 percent sample can be used to detect time windows where the streaming sample is biased.",
             "A reference sample is the known method for bias detection. It is listed in section 3b."],
            ["Pfeffer, Mayer, Morstatter (2018), EPJ Data Science 7:50",
             "The 1 percent sample can be steered. The authors report that about 100 injected accounts were "
             "enough to shift a topic sample.",
             "No sample is treated as random. Source manipulation is named as a risk."],
            ["Poudel and Weninger (2024), WWW 2024, arXiv 2401.15479",
             "Search engine result pages favour popular posts and under represent political, explicit and "
             "vulgar posts. Sentiment is more positive. Topical gaps are large. The authors conclude that "
             "search engine results are not a viable replacement for social media API access.",
             "Most important limit for this design. The zero key path reads search engine indexes, so zero view "
             "and zero follower posts are unlikely to appear. Stated in section 9."],
            ["Pfeffer, Mooseder, Lasser, Hammer, Stritzel, Garcia (2023), ICWSM 17(1):720 to 729",
             "The academic full archive endpoint can produce almost complete samples for many search terms. The "
             "v2 endpoint gave better samples than v1.1.",
             "The only route in this literature to near complete samples is the paid full archive. It is the "
             "basis of roadmap option 2 in section 10."],
            ["Pfeffer, Matter, Jaidka and others (2023), ICWSM, arXiv 2301.11429",
             "A complete 24 hour dataset of 375 million posts from 21 September 2022 was published as a baseline.",
             "A candidate benchmark for measuring recall. Not used in this release."],
            ["Bruns and Weller (2014), Aslib Journal of Information Management 66(3)",
             "Representativeness and validity are the main challenges. The choice of hashtag or keyword creates "
             "bias that must be declared.",
             "Keyword choice and source choice are declared in the methodology document."],
            ["VBEST, EPJ Data Science (2022), article 9",
             "Probability based sampling through the search endpoint gave lower overall bias than common search "
             "methods. Earlier work sampled random user IDs and then collected all of their posts.",
             "A possible method for the paid tier. Not built in this release."],
            ["Variation across Scales, arXiv 2003.09557 (2020)",
             "Under rate limits, filtered streams lost 47.28 and 8.47 percent of posts in two sample sets. Rate "
             "limit messages estimate the missing volume with low error.",
             "A way to disclose loss. Sources in this build do not expose such messages, so it is a future step."],
            ["Sampled datasets and polarization, arXiv 2406.19867 (2024)",
             "Keyword samples can be representative only when keywords are chosen with great care. Poor "
             "keywords cause substantial political bias.",
             "Keyword choice is the user's responsibility and is stated on screen and in the methodology."],
        ], [W * 0.27, W * 0.41, W * 0.32]),
        PageBreak(),
    ]


def methods():
    return [
        P("3b. Methods catalogue", "h1"),
        P("Fifteen distinct methods appear in the works above. Each one needs either a complete reference "
          "dataset or live access to a platform. None was run in this build, because the build environment "
          "cannot reach the platform or the open search sources. The catalogue records what each method does "
          "so that a later run can be designed without guesswork. Methods beyond these fifteen were not found "
          "in the search results and are not listed."),
        grid([
            ["Method", "What it measures", "Source work", "Needs"],
            ["M1 Firehose comparison", "Coverage of a sample against the full stream", "Morstatter 2013",
             "Complete data"],
            ["M2 Daily coverage ratio", "Sample count divided by complete count, per day", "Morstatter 2013",
             "Complete data"],
            ["M3 Kendall tau on top hashtags", "Agreement of ranked hashtag lists", "Morstatter 2013; Tromble 2017",
             "Complete data"],
            ["M4 Logit on sampling", "Which post features predict inclusion in a sample", "Tromble 2017",
             "Complete data"],
            ["M5 Bootstrap bias window", "Time windows where a sample deviates by more than 3 sigma",
             "Morstatter 2014", "Reference sample"],
            ["M6 OLS on daily keyword counts", "Trend match between sample and complete data",
             "Pfeffer et al. 2019 (Representing the Twittersphere)", "Complete data"],
            ["M7 Rate limit loss estimate", "Missing volume from rate limit messages", "arXiv 2003.09557",
             "Rate limit messages"],
            ["M8 Random user ID sampling", "Probability sample from random account identifiers",
             "Hino and Fahey, cited in VBEST 2022", "Account identifiers"],
            ["M9 VBEST", "Velocity based probability sample through search", "VBEST 2022", "Search endpoint"],
            ["M10 Seed account collection", "All posts by chosen accounts and their replies or shares",
             "arXiv 2406.19867", "Account list"],
            ["M11 Keyword selection check", "Bias from chosen keywords", "arXiv 2406.19867", "Complete data"],
            ["M12 Search result page comparison", "Bias of search engine results against complete data",
             "Poudel and Weninger 2024", "Complete data"],
            ["M13 Sample injection test", "Whether a sample can be steered by seeded posts",
             "Pfeffer, Mayer, Morstatter 2018", "Live platform access"],
            ["M14 Account over representation", "Accounts that appear more often than expected",
             "Pfeffer, Mayer, Morstatter 2018", "Sample data"],
            ["M15 Complete day baseline", "A full 24 hour set to test recall against",
             "Pfeffer et al. 2023", "Published dataset"],
        ], [W * 0.27, W * 0.33, W * 0.24, W * 0.16]),
        P("<b>Result of the catalogue.</b> No method above can estimate the recall of this tool using only the "
          "zero key sources, because each one needs a complete reference or live platform access. That is the "
          "reason the limits in section 9 are stated as they are."),
        PageBreak(),
    ]


def decisions():
    return [
        P("4. Decisions and the reasons for them", "h1"),
        P("Each decision below was taken with the user or follows directly from a stated constraint. The "
          "record of the reasoning is the same as the methodology document in the repository."),
        *bullets([
            "<b>Stay zero key.</b> The user declined the paid official API. This keeps the product free to "
            "run and keeps any operator from holding a platform credential.",
            "<b>No scraping of the platform.</b> The terms and the crawler rules rule it out. The design "
            "reads only public pages that the existing engines already index.",
            "<b>Windows of 24, 48, 72 hours, and 7 days</b> sit beside the existing 10 day, 30 day, and any "
            "time choices. The short windows answer the question of recency without any new source.",
            "<b>Age buckets computed in India Standard Time.</b> Buckets are under 24 hours, 24 to 48 "
            "hours, 48 to 72 hours, 3 to 7 days, older, undated, and future. Undated results are never "
            "placed in a dated bucket. Future dates are kept separate so a clock error is visible.",
            "<b>Counts in the completion event,</b> not in each card. The page shows totals in the status "
            "bar, and the cards keep their own times.",
            "<b>Watch mode in the browser,</b> every 2 minutes. It reruns the same keyword and adds only "
            "results whose canonical link has not been seen. It does not run on a server, so no background "
            "traffic continues after the page is closed.",
            "<b>A written methodology record in the repository.</b> The decisions and limits are in a file "
            "that a reviewer can read, change, and cite.",
        ]),
        PageBreak(),
    ]


def changes():
    return [
        P("5. What changed, file by file", "h1"),
        P("The change set is commit fca00e4 on the working branch, merged to main as commit 6410a27 "
          "through pull request 4. The table lists the changed files and their size in lines."),
        grid([
            ["File", "Lines changed", "What changed"],
            ["tweetxfind/config.py", "+2", "Adds the 48 hour and 72 hour window values to the registry."],
            ["tweetxfind/models.py", "3 added, 1 removed", "The search request accepts 48h and 72h. The completion event "
             "gains a buckets field."],
            ["tweetxfind/timeutil.py", "+22", "Adds the bucket table and the function that assigns each "
             "result to a bucket, with boundary handling for undated and future values."],
            ["tweetxfind/stream.py", "+10", "The completion payload fills the bucket counts for each search."],
            ["tests/test_buckets.py", "+56", "Six tests for boundaries, undated and future values, window "
             "registration, request acceptance, and 48 hour membership."],
            ["frontend/src/App.tsx", "94 added, 26 removed", "Adds the watch control, the recheck timer, and deduplication "
             "by canonical link. Keeps the list when a recheck runs."],
            ["frontend/src/components/StatsBar.tsx", "+10", "Shows one chip per non-empty age bucket."],
            ["frontend/src/components/WindowSelector.tsx", "+2", "Adds the 48 hour and 72 hour choices."],
            ["frontend/src/types.ts", "3 added, 1 removed", "Types for the new window values and the bucket map."],
            ["frontend/src/styles.css", "+45", "Styles for the watch control and the bucket chips."],
            ["docs/methodology/ZERO-KEY-COVERAGE.md", "+53", "The methodology record: research, decisions, "
             "limits, and rerun guidance."],
        ], [W * 0.34, W * 0.14, W * 0.52]),
        PageBreak(),
    ]


def architecture():
    return [
        P("6. How the new parts work", "h1"),
        P("<b>Window registry.</b> Each window is a name and a number of hours. The 48 hour window is 48 "
          "hours, the 72 hour window is 72 hours, and the 7 day window is 168 hours. The search request "
          "accepts only names in the registry, so an unknown window is rejected before any source is "
          "contacted."),
        P("<b>Age bucket assignment.</b> The publication time of each result is converted to India Standard "
          "Time. The age is the difference between now and that time. The first bucket whose range contains "
          "the age is used. A missing time goes to the undated bucket. A time after now goes to the future "
          "bucket. The rule is deterministic, so the same result always lands in the same bucket for the "
          "same clock."),
        P("<b>Completion payload.</b> When a search ends, the server sends the count of results in each "
          "bucket with the totals. The page reads that map and shows a chip for each bucket that has at "
          "least one result."),
        P("<b>Watch mode.</b> When watch mode is on, a timer starts the same search every 2 minutes, but only "
          "if no search is running. Each incoming result is checked against the set of canonical links seen "
          "so far in this session. A link already seen is ignored. The counter next to the control shows how "
          "many results the last check added."),
        P("<b>Methodology record.</b> The record names the sources, the decisions, the limits, and the "
          "rerun guidance. It is written so that a reader can check each statement against the code."),
        PageBreak(),
    ]


def screens():
    return [
        P("7. The interface as it stands", "h1"),
        P("The screenshots below were taken from the running application. The results screenshot uses sample "
          "data that was written for the demonstration and is labelled as sample data in the file name."),
        shot("01-landing-desktop.png", "Figure 1. The landing page on a desktop screen."),
        shot("02-health-panel.png", "Figure 2. The health panel showing the state of each source."),
        PageBreak(),
        shot("03-live-search-no-egress.png", "Figure 3. A live search in an environment with no outside "
             "access. The sources report that they cannot be reached."),
        shot("04-results-SYNTHETIC-DATA.png", "Figure 4. Result cards with sample data. The sample data is "
             "synthetic and is shown only to demonstrate the layout."),
        PageBreak(),
    ]


def verification():
    return [
        P("8. Verification and what it shows", "h1"),
        grid([
            ["Check", "Result", "What it shows"],
            ["Python test suite", "170 tests passing on the merged code",
             "The bucket rules, the window registry, the request validation, and the earlier behaviour all pass."],
            ["Frontend type check", "Passing", "The new state and the new props match their types."],
            ["Frontend production build", "Passing", "The new interface compiles into the served bundle."],
            ["Browser check of window choices", "Passing", "Five windows from the earlier build and the two new "
             "windows appear in the selector in the order shown."],
            ["Browser check of watch control", "Passing", "The control is disabled until a search has been "
             "run, and it changes to a watching state when turned on."],
            ["Browser check of age chips", "Not shown in this check",
             "The check used a mocked stream without bucket counts. The server sends the counts and the unit tests "
             "cover them, but the chips were not seen rendered end to end in this check."],
        ], [W * 0.27, W * 0.27, W * 0.46]),
        P("What the checks do not show: how many results the live sources return for any keyword, how often "
          "they return them, and how close the results are to a complete list. Those questions need a live run "
          "on a machine with open access. The build environment could not perform that run."),
        PageBreak(),
    ]


def limits():
    return [
        P("9. Limits, stated plainly", "h1"),
        *bullets([
            "<b>Coverage is partial.</b> A post that no zero key source indexes will not appear, whatever the "
            "window.",
            "<b>Results are not real time.</b> Each search returns what the sources expose at that moment. The "
            "cache holds results for 20 minutes.",
            "<b>Watch mode is a 2 minute check,</b> not a live stream. Results appear after the next check.",
            "<b>Zero view and zero follower posts appear only</b> when a source exposes them. Engagement numbers "
            "are not guaranteed.",
            "<b>Search engine results are biased toward popular posts.</b> A 2024 comparison found that search "
            "engine result pages under represent political, explicit and vulgar posts and leave large topical gaps. "
            "This build depends on search engine indexes, so the same bias applies here.",
            "<b>Sources can rate limit or block requests.</b> The application backs off and pauses a source after "
            "repeated failures.",
            "<b>Searches and results are logged locally</b> for the operator, and cached in memory for 20 "
            "minutes.",
            "<b>No live benchmark has been run</b> across the sources, so no recall figure is stated.",
            "<b>No legal review has been carried out.</b> The legal summaries reviewed in the research are "
            "summaries and are not advice.",
        ]),
        PageBreak(),
    ]


def roadmap():
    return [
        P("10. Depth of the next step, if the user chooses it", "h1"),
        P("The one route to deeper keyword coverage that the research found is the paid official API. Two "
          "options exist. Each is a decision for the user, and neither is built in this release."),
        grid([
            ["Option", "What it would add", "What it would cost to run"],
            ["Stay zero key (current)", "Partial coverage, 2 minute rechecks, age buckets",
             "No platform cost. Limits as in section 9."],
            ["Paid official API with the user's own key", "Keyword search over the last 7 days on the standard "
             "tier, with a cap that the operator sets", "Reported at about $0.005 per post read. Cost is "
             "proportional to the number of posts read (table below)."],
        ], [W * 0.30, W * 0.38, W * 0.32]),
        P("<b>Cost arithmetic.</b> The figures below multiply the reported read price by the number of posts. "
          "They are arithmetic, not a quote, and the price should be checked against the official price list "
          "before any budget is set."),
        grid([
            ["Posts read", "Reported cost at $0.005 per read"],
            ["10,000", "$50"],
            ["100,000", "$500"],
            ["1,000,000", "$5,000"],
            ["3,000,000 (monthly cap for self serve accounts)", "$15,000"],
        ], [W * 0.6, W * 0.4]),
        P("<b>Design of that option, if chosen.</b> A separate adapter would read a key from the environment, "
          "never from the repository. It would follow the pagination token until it is absent. It would stop at "
          "a spend cap set in configuration, and it would show the running cost on screen. Keys and results "
          "would never be written to the repository."),
        PageBreak(),
    ]


def install():
    return [
        P("11. Install and run on Windows Command Prompt", "h1"),
        P("These steps use the Windows Command Prompt, cmd.exe. Run them in the folder that holds the "
          "repository."),
        *bullets([
            "Create the environment: <font face=\"Courier\">python -m venv .venv</font>",
            "Activate it: <font face=\"Courier\">call .venv\\Scripts\\activate.bat</font>",
            "Install the Python package: <font face=\"Courier\">pip install -e \".[dev]\"</font>",
            "Install and build the interface: <font face=\"Courier\">cd frontend</font>, then "
            "<font face=\"Courier\">npm install</font>, then <font face=\"Courier\">npm run build</font>, then "
            "<font face=\"Courier\">cd ..</font>",
            "Start the server: <font face=\"Courier\">python -m tweetxfind.cli serve --port 8000</font>",
            "Open the page at <font face=\"Courier\">http://127.0.0.1:8000/</font>",
        ]),
        P("Run the tests with <font face=\"Courier\">python -m pytest tests</font>. The npm audit on the "
          "Windows clone reported two advisories, one moderate and one critical. They are listed here so the "
          "operator can decide how to handle them. The forced fix was not applied, because it can change "
          "major versions of the build tools."),
        PageBreak(),
    ]


def appendix():
    return [
        P("12. Traceability appendix", "h1"),
        P("Each row ties a claim in this report to the commit, the file, and the record that hold it."),
        grid([
            ["Claim", "Commit or pull request", "Location in the repository"],
            ["Five windows before the change", "db4b114 (main before this change)", "tweetxfind/config.py"],
            ["Windows of 48 and 72 hours added", "fca00e4, merged in 6410a27 (PR 4)", "tweetxfind/config.py"],
            ["Age buckets assigned", "fca00e4", "tweetxfind/timeutil.py"],
            ["Bucket counts in the completion event", "fca00e4", "tweetxfind/stream.py, tweetxfind/models.py"],
            ["Watch mode and deduplication", "fca00e4", "frontend/src/App.tsx"],
            ["Bucket chips in the status bar", "fca00e4", "frontend/src/components/StatsBar.tsx"],
            ["Methodology record", "fca00e4", "docs/methodology/ZERO-KEY-COVERAGE.md"],
            ["Tests of the new rules", "fca00e4", "tests/test_buckets.py"],
            ["Earlier report removed before this one", "e89d5f1", "docs/report/"],
            ["Demo video and subtitles", "26bb4d3", "docs/report/TweetXFind-Demo-4K.mp4 and .srt"],
            ["Report generator", "This release", "scripts/build_report.py"],
        ], [W * 0.36, W * 0.30, W * 0.34]),
        P("<b>Sequence of the work.</b> The starting point was reviewed, then the requirements were broken down, "
          "then the research was run, then the decisions were taken with the user, then the change set was "
          "written, tested, merged, and documented in this report. The record of each step is in the commits "
          "listed above."),
        PageBreak(),
    ]


def build():
    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
                            topMargin=18 * mm, bottomMargin=20 * mm,
                            title="TweetXFind Product Report v3", author="TweetXFind")
    story = []
    for part in (cover, summary, starting_point, requirements, research, literature, methods, decisions, changes,
                 architecture, screens, verification, limits, roadmap, install, appendix):
        story += part()
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print("wrote", OUT)


if __name__ == "__main__":
    build()
