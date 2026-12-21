#!/usr/bin/env python3
"""Build the ENGN-F1 Research report: keyless tools, methods, and the Facebook question.

Output: docs/report/ENGN-F1-Research.pdf
Requires reportlab. Source checks were made from public documentation pages in
December 2026. Nothing in this report is a live result from the build sandbox.
"""

from __future__ import annotations

import sys
from pathlib import Path

from reportlab.platypus import PageBreak, Spacer

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import build_reports as br  # noqa: E402
import report_kit as kit  # noqa: E402

P = kit.P
mm = kit.mm


def cover():
    return [
        Spacer(1, 22 * mm),
        P("ENGN-F1", "title"),
        P("Research: keyless discovery tools and methods for open-web keyword search, "
          "including the Facebook question", "subtitle"),
        Spacer(1, 6 * mm),
        kit.glass([
            P("Date: 21 December 2026. Scope: research only. No code in the product changed by this document.", "body"),
            P("Rules applied: zero API keys, zero login, zero cookies, zero CAPTCHA or proof-of-work bypass, "
              "no Tor, no VPN, no Docker.", "body"),
            P("Evidence: public documentation pages read in December 2026. The build sandbox cannot reach the "
              "live services, so no tool in this report was run live here. Each claim is labelled with its source.",
              "body"),
        ]),
        Spacer(1, 6 * mm),
    ]


def body():
    f = []
    f.append(P("1. Summary", "h1"))
    f.append(P("ENGN-F1 needs keyword discovery without API keys, logins, or bypasses. This report compares the "
               "tools and methods that could meet that rule, rates each one, and states the limits of each. "
               "The main findings are these."))
    f += kit.bullets([
        "<b>X and Twitter:</b> no zero-key route is acceptable under the rules. The 200 result work in the "
        "Avi reports depended on public public X mirrors. That is an unofficial mirror of X content, so it is "
        "excluded here, and this report does not reproduce it.",
        "<b>News:</b> GDELT DOC 2.0 is a documented keyless search over news from 65 languages. It is "
        "rate limited and covers only the last three months, so it is a good candidate for a news channel.",
        "<b>Public social posts:</b> Mastodon exposes public hashtag timelines without a key on instances that "
        "allow unauthenticated access. It is a candidate for a social channel, limited to hashtags and to "
        "instances that allow it.",
        "<b>Bluesky:</b> keyword search now refuses unauthenticated requests. Adding an app password would be a "
        "login, which the rules forbid, so Bluesky search is excluded.",
        "<b>Facebook:</b> there is no zero-key route. The only legitimate routes are the Meta Content Library, "
        "which is limited to approved non-profit research, and the Graph API, which needs a Meta app token. "
        "Session hijacking and scraping are excluded.",
    ])

    f.append(P("2. Rules and why they decide the answer", "h1"))
    f.append(P("Every candidate is tested against the same six rules. A tool that breaks one rule is excluded, "
               "even if it returns more results."))
    f.append(kit.grid([
        ["Rule", "What it means in practice", "Effect on candidates"],
        ["Zero API keys", "No paid or free key stored or requested", "Excludes Bluesky app passwords and any keyed tool"],
        ["Zero login", "No personal account, session, or token from a user", "Excludes session reuse and browser hijack"],
        ["Zero cookies", "No cookie jars or guest token scraping", "Excludes cookie based X clients"],
        ["No CAPTCHA or PoW bypass", "Detect a challenge, stop, and report it", "Excludes solvers and proof-of-work code"],
        ["No Tor, VPN, Docker", "Plain local Python service", "Excludes Tor routed engines"],
        ["Terms respected", "Use the public, documented interface only", "Excludes unofficial mirrors of X content"],
    ], [34 * mm, 70 * mm, kit.W - 104 * mm]))
    f.append(Spacer(1, 3 * mm))

    f.append(P("3. Catalogue of tools and methods", "h1"))
    f.append(P("Each row lists the access method, whether it needs a key, what it covers, its limits, and the "
               "verdict for ENGN-F1. Verdicts use three labels: <b>Adopt</b> (fits the rules and can be built), "
               "<b>Review</b> (fits the rules but needs a terms check), and <b>Exclude</b> (breaks a rule)."))
    rows = [
        ["Tool or method", "Access", "Key?", "Coverage and limits", "Verdict"],
        ["GDELT DOC 2.0 API", "Documented JSON API, article list and timeline modes",
         "No key", "News in 65 languages. Rolling 3 month window. Max 250 records per call, no paging. "
         "About one request every 5 seconds, else HTTP 429.", "<b>Adopt</b> as news channel"],
        ["Mastodon public timelines", "Documented public tag timeline and public timeline",
         "No key where the instance allows it", "Hashtag timelines, max 40 per call on the public timeline. "
         "Some instances require a token, and the response may be empty.", "<b>Adopt</b> with per instance check"],
        ["Meta Content Library and API", "Official research program, secure cleanroom",
         "Approval required", "Facebook and Instagram public content. Only for approved non-profit research. "
         "Runs in a secure environment, and results are exported under terms.", "<b>Exclude</b> for the app, "
         "possible for a research partner"],
        ["Graph API for Facebook", "Official API with app token and review", "Meta app token",
         "Covers content the app owns or is permitted to read. It is not a public keyword search.",
         "<b>Exclude</b> (key required)"],
        ["Bluesky AT Protocol search", "Public AppView searchPosts",
         "App password now needed", "Other reads still answer without credentials. Keyword search is "
         "refused without a login.", "<b>Exclude</b> (login needed)"],
        ["Public news RSS feeds", "Plain RSS from publishers", "No key",
         "Only what publishers publish in the feed. Coverage is narrow and depends on each site.",
         "<b>Review</b> per publisher terms"],
        ["Official X API", "Paid X API with key", "Key and payment",
         "Official search, but paid and keyed.", "<b>Exclude</b> (key required)"],
        ["public X mirrors (used by the 200 result work)", "Unofficial mirror of X pages",
         "No key", "Unofficial mirror of X content. Availability depends on each mirror.",
         "<b>Exclude</b> (unofficial X access)"],
        ["Browser session reuse (OpenCLI in the briefing)", "Drives the user's logged in browser",
         "Uses the user's login", "Reads with the user's account, cookies, and IP.", "<b>Exclude</b> (login and cookies)"],
        ["Startpage or DuckDuckGo through Tor", "Scraping search engines through Tor",
         "No key", "Blocked by bot challenges. Solving them is a bypass.", "<b>Exclude</b> (Tor and bypass)"],
    ]
    f.append(kit.grid(rows, [33 * mm, 38 * mm, 25 * mm, 50 * mm, kit.W - 146 * mm]))
    f.append(PageBreak())

    f.append(P("4. Method families", "h1"))
    f.append(P("Tools fall into four method families. Each family has a different failure mode, which is why the "
               "design uses one channel per family and does not depend on any single source."))
    f.append(P("4.1 Documented keyless query APIs", "h2"))
    f += kit.bullets([
        "Method: send a query string with time and language filters, read JSON, and map it to the channel contract.",
        "Strength: stable schema, no scraping, and clear rate limit answers.",
        "Weakness: limited coverage and time windows. GDELT stops at three months and returns at most 250 articles per call.",
    ])
    f.append(P("4.2 Public timelines of open protocols", "h2"))
    f += kit.bullets([
        "Method: read public hashtag or public timelines from open protocol servers that publish them.",
        "Strength: documented public endpoints, and posts are real posts from the author's own server.",
        "Weakness: keyword search is by hashtag only, coverage depends on each instance, and some instances "
        "require a token.",
    ])
    f.append(P("4.3 Official research programs", "h2"))
    f += kit.bullets([
        "Method: apply for access, then query inside an approved environment. Meta Content Library is the example.",
        "Strength: the most complete data, with official support.",
        "Weakness: approval is limited to qualifying research, data stays in the secure environment, and a "
        "consumer app cannot use it.",
    ])
    f.append(P("4.4 Feeds and publisher pages", "h2"))
    f += kit.bullets([
        "Method: read the RSS or sitemap that a publisher offers, then filter by keyword locally.",
        "Strength: the publisher offers the feed on purpose.",
        "Weakness: narrow, uneven, and reliant on each publisher's terms. Each feed needs its own review.",
    ])

    f.append(P("5. The Facebook question", "h1"))
    f.append(P("The request asked for a zero-API route for Facebook. No such route exists that also follows the "
               "rules. The reasons are below, and the report gives the legitimate options."))
    f += kit.bullets([
        "<b>Public browsing is not keyword search.</b> Facebook does not offer public keyword search to an "
        "unlogged client, and the rules do not allow login reuse.",
        "<b>Meta Content Library:</b> this is the only official route to public Facebook content without a "
        "per-app key. Eligibility is limited to academic or non-profit research with a scientific or public "
        "interest purpose. The application is reviewed by an external body, the work runs in a secure "
        "environment, and sanctioned jurisdictions are excluded. The page says approval takes 2 to 3 weeks. "
        "It is not a feature a consumer app can ship.",
        "<b>Graph API:</b> requires a Meta app and token, which the rules forbid.",
        "<b>Browser session reuse:</b> the briefing describes driving the user's logged in Chrome. That uses "
        "cookies and the user's account, so it is excluded.",
    ])
    f.append(P("Conclusion for Facebook: ENGN-F1 can list Facebook as an out of scope source and link to the "
               "Meta Content Library for qualifying researchers. It cannot search Facebook under the stated rules."))

    f.append(P("6. Recommended design for ENGN-F1", "h1"))
    f += kit.bullets([
        "Add GDELT as a news channel behind the existing channel contract, with a 5 second gap between calls and "
        "a clear status when it returns 429.",
        "Add Mastodon public hashtag timelines as a social channel. Probe each configured instance at startup "
        "and drop instances that refuse unauthenticated reads.",
        "Keep Facebook, Bluesky search, X, and public X mirror out of the product. Show them in the status panel as "
        "excluded with the reason, so users see why they are missing.",
        "Give every channel the same result shape and a single status line, so the UI can show which source "
        "answered and which did not.",
        "Test each new channel with recorded fixtures, not live calls, unless the environment can reach the source.",
    ])

    f.append(P("7. Open items and limits", "h1"))
    f += kit.bullets([
        "No live run of GDELT or Mastodon was made from the build sandbox, because outbound access is limited to "
        "GitHub, npm, and PyPI hosts.",
        "The 200 result claim in the Avi report could not be checked here. It depends on public X mirrors, which "
        "are excluded, so the claim is not used.",
        "Publisher RSS terms have not been reviewed for each feed.",
        "A 'better than both' result cannot be shown without live comparison, and this report does not claim one.",
    ])

    f.append(P("8. Sources", "h1"))
    f += kit.bullets([
        "GDELT DOC 2.0 API, rate limit and operators. https://hot.dev/pkg/hot.dev/gdelt/readme and "
        "https://jentic.com/apis/api.gdeltproject.org/gdelt",
        "Meta Content Library and API, eligibility and cleanroom access. "
        "https://transparency.meta.com/researchtools/meta-content-library/ and "
        "https://developers.facebook.com/docs/content-library-and-api/get-access/ and "
        "https://developers.facebook.com/docs/content-library-and-api",
        "Bluesky searchPosts authentication change. https://github.com/cyanheads/bluesky-mcp-server/issues/32 and "
        "https://dev.to/ethan_teague/how-to-scrape-bluesky-data-in-2026-posts-profiles-and-search-1a2k",
        "Mastodon timelines API, public and tag timelines. https://docs.joinmastodon.org/methods/timelines/",
        "Avi reports, 20 and 21 December 2026, for the public X mirror and OpenCLI details: the uploaded PDFs and the "
        "catch-up briefing.",
    ])
    return f


if __name__ == "__main__":
    br.build("ENGN-F1-Research.pdf", "ENGN-F1 Research", cover(), body())
