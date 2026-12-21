#!/usr/bin/env python3
"""Build two Facebook documents for ENGN-F1.

  docs/report/ENGN-F1-Facebook-Research.pdf  what Facebook allows, what it does not, and why
  docs/report/ENGN-F1-Facebook-Proposal.pdf  a proposal only. Nothing here is implemented.

Status of the work: research and proposal only. The project owner has asked that implementation wait.
Sources: public Meta documentation and third party summaries read in December 2026, plus the three
uploaded Avi reports and the catch-up briefing. No live Facebook call was made from the build sandbox.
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


def research_cover():
    return [
        Spacer(1, 22 * mm),
        P("ENGN-F1 Facebook Research", "title"),
        P("What Facebook allows, what it does not allow, and what that means for keyword search", "subtitle"),
        Spacer(1, 6 * mm),
        kit.glass([
            P("Date: 21 December 2026. Status: research complete. Implementation: on hold, as the project owner asked.", "body"),
            P("Rules: zero API keys, zero login, zero cookies, zero CAPTCHA or proof of work bypass, no Tor, no VPN, no Docker.", "body"),
            P("Evidence: public Meta documentation read in December 2026, and the uploaded reports. The build sandbox "
              "cannot reach Facebook, so no Facebook call was made.", "body"),
        ]),
    ]


def research_body():
    f = []
    f.append(P("1. Answer in one paragraph", "h1"))
    f.append(P("Facebook has no public keyword search that a zero key, zero login app can use. Every official route "
               "needs an app, a token, or an approval process. The one route that reads public Page content is the "
               "Page Public Content Access feature, which needs App Review and Business Verification, and Meta limits "
               "its use to analyzing or displaying posts and engagement on Pages. Personal profiles and public posts "
               "outside Pages are not reachable through any official path that suits this project. Scraping, session "
               "reuse, and bypass methods are excluded by the rules."))

    f.append(P("2. What the official Facebook surfaces are", "h1"))
    f.append(kit.grid([
        ["Surface", "What it gives", "What it needs", "Fit for ENGN-F1"],
        ["Pages API (Graph API)", "Read and publish posts, comments, insights for Pages the person manages",
         "A Page access token from a person with a role on the Page. Advanced Access for others", "Only the user's own Pages. Not keyword search"],
        ["Page Public Content Access", "Reads public posts, comments, and engagement on Pages you do not manage. Includes the Pages Search API",
         "App Review, Business Verification, screen recording, and an allowed use of analysis or display", "Partial: Page level only, after review"],
        ["Page Public Metadata Access", "Like and follower counts, public About details, for many Pages",
         "App Review and Business Verification. Superseded by Page Public Content Access if that is requested", "Partial: metadata only"],
        ["Meta Content Library and API", "Full public content archive of Facebook and Instagram for research",
         "Approval as a non-profit academic or research body, a secure cleanroom, and no sanctioned jurisdiction", "No for an app. Possible for a research partner"],
        ["Personal profile and friend data", "Not public to third parties", "Login and consent of each user", "Excluded by rules"],
    ], [33 * mm, 52 * mm, 58 * mm, kit.W - 143 * mm]))
    f.append(Spacer(1, 3 * mm))
    f.append(P("Facts from Meta documentation: Page Public Content Access allows an app to reach the Pages Search API and read public "
               "posts and comments on Pages, and the stated use is analysis or display of Page posts and engagement. Meta "
               "states that without this feature, a live app cannot see Page public content on Pages it does not manage. "
               "The Page API page states that Standard Access permissions work only for app users with a role on the app, "
               "and that Business Verification is required for Advanced Access.", "small"))

    f.append(P("3. What the app can do, and what it cannot do", "h1"))
    f.append(P("3.1 Can do, with approval", "h2"))
    f += kit.bullets([
        "Search Pages through the Pages Search API under Page Public Content Access, then read the Page feed and public comments.",
        "Show Page posts and engagement counts in the results, with attribution to the Page and a link to the post.",
        "Show public Page metadata such as follower and like counts under Page Public Metadata Access.",
        "Read the user's own Pages after the user grants pages_show_list and pages_read_engagement.",
    ])
    f.append(P("3.2 Cannot do, under any route that fits the rules", "h2"))
    f += kit.bullets([
        "Keyword search across all public Facebook posts. Official routes are limited to Pages, and to research under the Content Library.",
        "Search personal profiles, friends, or groups without each user's consent.",
        "Use a logged in browser session, cookies, or a session cookie from the user's Chrome. The briefing describes this route through OpenCLI. It is excluded because it reuses the user's login and cookies.",
        "Scrape facebook.com pages through Tor, proxy rotation, or a headless browser that solves challenges. Excluded by the bypass rule.",
        "Use a keyless third party mirror of Facebook. Those are unofficial access to Facebook content and break the terms rule.",
    ])

    f.append(P("4. How this compares to the earlier X work", "h1"))
    f.append(P("The uploaded Avi reports describe a route for X: unofficial public X mirrors gave 200 tweets for a query, and the "
               "Startpage leg was stopped with a challenge response instead of being bypassed. That result is not a model for "
               "Facebook. public X mirrors X content, and the same kind of mirror does not exist for Facebook without breaking "
               "the terms rule. For Facebook, the only honest result is the official route, with a Page scope and an approval "
               "process. The reports do not show a Facebook result of any kind."))

    f.append(P("5. Lessons from the uploaded reports that apply here", "h1"))
    f += kit.bullets([
        "Verify each channel with a fixed fixture before a live run. The reports show that live results shift from day to day.",
        "Count the result the user actually sees, not a module count. Report 3 shows the 200 result was measured in the UI.",
        "Show failure as a status line with a reason. The reports used challenge and fail states rather than silent empty results.",
        "Stop on a challenge. Do not solve it. The Startpage proof of work code was removed for this reason.",
        "Keep a dated record of every experiment, including failures. The three reports do this.",
    ])

    f.append(P("6. Sources", "h1"))
    f += kit.bullets([
        "Page Public Content Access, Meta for Developers. https://developers.facebook.com/docs/features-reference/page-public-content-access/",
        "Page Public Metadata Access, Meta for Developers. https://developers.secure.facebook.com/documentation/development/features-reference/page-public-metadata-access",
        "Meta Content Library and API, eligibility and cleanroom access. https://developers.facebook.com/docs/content-library-and-api/get-access/",
        "Facebook Page API summary, last verified 17 November 2026. https://www.unipile.com/facebook-page-api/ (third party summary; check against Meta's pages)",
        "Uploaded reports: Avi doc (2), Avi doc (3), Avi doc (4). Catch-up briefing: agent-catchup-osint-engn-f1.md.",
    ])
    return f


def proposal_cover():
    return [
        Spacer(1, 22 * mm),
        P("ENGN-F1 Facebook Proposal", "title"),
        P("A plan for a Page scoped Facebook channel, written for review. Not implemented.", "subtitle"),
        Spacer(1, 6 * mm),
        kit.glass([
            P("Status: PROPOSAL ONLY. The project owner has asked that implementation wait. This document does not claim that any code was written for it.", "body"),
            P("Gist: the app can add a Facebook channel that reads public Page posts after Meta approves the app. It cannot search all of Facebook.", "body"),
        ]),
    ]


def proposal_body():
    f = []
    f.append(P("1. The gist", "h1"))
    f.append(P("If approved, ENGN-F1 gets a Facebook channel that searches Pages and reads their public posts and "
               "comments. Results are limited to Pages, and only after Meta approves the app. Before approval, the "
               "channel reports itself as unavailable with the reason, as the other channels do."))

    f.append(P("2. Preconditions (outside the code)", "h1"))
    f += kit.bullets([
        "A Meta developer app and a verified business, which Meta requires for Advanced Access.",
        "App Review for Page Public Content Access, with a screen recording, a description, and an allowed use of analysis or display.",
        "A public privacy policy and data handling statement that match the review submission.",
        "A decision by the project owner to start. Until then, no code is merged.",
    ])

    f.append(P("3. Design, if approved", "h1"))
    f += kit.bullets([
        "Channel contract: the same interface as the existing channels, with a check() that reports 'not approved' "
        "when the token or app review is missing.",
        "Search: the Pages Search API under the approved feature, then the Page feed and public comments for the matched Pages.",
        "Token: a server side app token stored outside the repository, never in the browser. No user login in the flow.",
        "Rate limits: honor the limit headers from Meta, back off on errors, and show the limit state in the status line.",
        "Results: each post keeps the Page name, the post link, the time, and public engagement counts.",
        "Tests: recorded fixtures for the Graph responses, and a failure fixture for each error code. No live calls in CI.",
    ])

    f.append(P("4. What this proposal will not do", "h1"))
    f += kit.bullets([
        "No session reuse, cookies, or logged in browser.",
        "No Tor, proxy rotation, CAPTCHA solving, or proof of work solving.",
        "No keyless mirror of Facebook.",
        "No search of personal profiles, friends, or groups.",
    ])

    f.append(P("5. Risks", "h1"))
    f += kit.bullets([
        "Approval may be refused or take weeks. The channel then stays unavailable.",
        "Meta can change the feature, the fields, or the terms at any time.",
        "Coverage is limited to Pages. Most personal posts are not reachable.",
    ])

    f.append(P("6. Decision needed", "h1"))
    f.append(P("Start the Meta app and business verification, or keep Facebook out of the product. The code work does not start until that decision is made."))
    return f


if __name__ == "__main__":
    br.build("ENGN-F1-Facebook-Research.pdf", "ENGN-F1 Facebook Research", research_cover(), research_body())
    br.build("ENGN-F1-Facebook-Proposal.pdf", "ENGN-F1 Facebook Proposal", proposal_cover(), proposal_body())
