#!/usr/bin/env python3
"""ENGN-F1 boss brief: what we can do, what we cannot do, and why. Output: docs/report/ENGN-F1-Boss-Brief.pdf"""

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
        Spacer(1, 20 * mm),
        P("ENGN-F1 Boss Brief", "title"),
        P("Capability and constraint analysis: what the open-web search can do, what it cannot do, "
          "and why", "subtitle"),
        Spacer(1, 6 * mm),
        kit.glass([
            P("Date: 23 December 2026. Audience: project sponsor. Classification: internal decision brief.", "body"),
            P("Governing constraints: zero API keys, zero authentication, zero session cookies, zero CAPTCHA or "
              "proof of work circumvention, no proxy or onion routing, no containerisation dependency.", "body"),
            P("Evidence basis: public platform documentation accessed in December 2026, the project test suite, "
              "and the repository's merged pull requests. The build environment has no outbound access to "
              "the live platforms, so no live platform response is claimed in this brief.", "body"),
        ]),
        Spacer(1, 6 * mm),
        P("Bottom line", "h1"),
        P("The product works end to end on zero-key, publicly documented sources. It does not and cannot search "
          "Facebook under the current constraints. A Facebook search requires an authenticated, approved, "
          "credentialed API client. Adding one changes the governing constraint, and that change is a sponsor "
          "decision, not an engineering decision."),
        P("No technical route exists that delivers a guaranteed fifty results per query for every search, on any "
          "source, under these constraints. Result volume is a function of platform indexing, publication "
          "volume, and platform rate limits, none of which the product controls."),
    ]


def body():
    f = [PageBreak()]
    f.append(P("1. Current capability", "h1"))
    f.append(P("The shipped product is a single search surface that fans a keyword query out to nine independent "
               "discovery channels in parallel. Each channel implements one contract: it honours its own circuit "
               "breaker before any network call, paces its requests, maps every failure to a status rather than an "
               "exception, applies a strict IST time-window filter before emitting results, and declares "
               "requires_key equal to None, which the registry audit enforces at build time."))
    f += kit.bullets([
        "Channels in production: X/Twitter (via the existing pipeline), Reddit and Threads (site restricted "
        "index search), DuckDuckGo News, BBC RSS, Reuters sitemap, Al Jazeera, GDELT DOC 2.0 (keyless news "
        "API, 250 record ceiling, 5 second pacing), and Mastodon public hashtag timelines (instance dependent).",
        "Quality gates: 170 plus automated tests, a policy gate that scans the source tree for forbidden "
        "credential and bypass patterns on every run, a typecheck, and a production build. All pass on the "
        "current branch. Continuous integration is green on the most recent pull request.",
        "Delivery history: pull requests 6, 7 and 8 are merged into main. The Vite toolchain was moved to 8.4.5, "
        "which clears all npm audit findings. The frontend runs on Node 20.19 or newer, or 22.12 or newer.",
    ])

    f.append(P("2. Capability boundary by source", "h1"))
    f.append(kit.grid([
        ["Source", "Access mode", "Credential", "Status under constraints", "Ceiling"],
        ["X/Twitter", "Existing pipeline, public index results", "None", "Operational, volume limited",
         "Historically six to seven results per query on the official-free path"],
        ["GDELT DOC 2.0", "Documented JSON news API", "None", "Compliant, operational",
         "250 records per call, three month window, one call per five seconds"],
        ["Mastodon", "Documented public timelines", "None where instance allows", "Compliant, instance dependent",
         "Hashtag only, up to 40 statuses per tag"],
        ["Reddit, Threads, DDG News, BBC, Reuters, Al Jazeera", "Public index or public feed", "None",
         "Compliant, depends on upstream index health", "Index dependent"],
        ["Facebook (Pages)", "Meta Graph API, Page Public Content Access", "App access token",
         "Blocked by constraint, not by code", "Pages only, after approval"],
        ["Facebook (personal, groups, full search)", "None lawful without a user grant", "User login",
         "Not permitted", "Not available"],
    ], [34 * mm, 42 * mm, 26 * mm, 42 * mm, kit.W - 144 * mm]))
    f.append(Spacer(1, 4 * mm))

    f.append(P("3. Why Facebook is not in the product", "h1"))
    f.append(P("Three independent constraints apply, and each is sufficient on its own."))
    f += kit.bullets([
        "Credential constraint. The only platform-sanctioned route to public Page content is the Graph API, which "
        "requires an app access token. A token is a credential. The governing policy prohibits API keys, so "
        "the product cannot call the Graph API without a documented policy exception.",
        "Authorisation constraint. Page Public Content Access is a restricted feature. It requires App Review, "
        "Business Verification, and an approved use case of analysing or displaying Page posts and engagement. "
        "It does not grant keyword search across Facebook, and it does not cover personal profiles, friends, or "
        "private groups. Internal records state the approval as granted by the owner. That claim has not been "
        "independently verified from this environment.",
        "Access method constraint. Every other route to Facebook content works by logging in, reusing session "
        "cookies, calling internal endpoints, or scraping rendered pages. Those are the methods used by the "
        "public scraper repositories that were reviewed. Each depends on account credentials or cookies, and "
        "some re-discover internal request identifiers after the platform changes them. The governing policy "
        "forbids each of these, and the platform terms restrict automated access in the same way.",
    ])
    f.append(P("Decision record: on the token exception question the owner answered no. The product therefore "
               "keeps Facebook out of its search. The Facebook module remains in the repository, unregistered, "
               "with tests and a runbook. It is not reachable from the application."))

    f.append(P("4. Why fifty results per query cannot be promised", "h1"))
    f += kit.bullets([
        "Indexing. Each source indexes a different slice of the open web. A keyword that occurs in few public "
        "documents yields few results, however the query is issued.",
        "Publication volume. A time window of 24 hours on a niche topic may legitimately contain fewer than "
        "fifty posts. A count of fifty is therefore not a property the product can enforce without fabricating "
        "results, which would be a correctness failure.",
        "Rate limits. GDELT allows one request every five seconds. Meta and X enforce per-app and per-user limits. "
        "A search that stops at a limit returns fewer results by design.",
        "Honest reporting. The product reports the actual count and the reason for any shortfall. Padding a count "
        "to a target would misrepresent the data to the user, so it is excluded.",
    ])

    f.append(P("5. What can be guaranteed", "h1"))
    f += kit.bullets([
        "Every result shown is a real, dated item from a named source, with a working link.",
        "Every failure is visible as a status: rate limited, refused, empty, misconfigured, or network error.",
        "No search uses a credential, a cookie, a proxy, or a bypass. The policy gate enforces this on every run.",
        "The build and the tests are reproducible from a clean clone on Windows with the commands in the runbook.",
    ])

    f.append(P("6. Options for the sponsor", "h1"))
    f.append(kit.grid([
        ["Option", "What changes", "Trade-off", "Engineering effort", "Recommendation"],
        ["A. Keep zero-key product as shipped", "Nothing. Facebook stays out of the app",
         "Constraint preserved. No Facebook coverage", "None", "Recommended until a policy decision is made"],
        ["B. Approve a scoped Graph API exception for Pages only",
         "Adds one token, one channel, status surfaced in the UI",
         "Policy change. Coverage limited to approved Pages. Token custody becomes a security duty",
         "Moderate. Module already built and tested", "Consider only with written policy amendment"],
        ["C. Remove Facebook entirely from roadmap", "Documentation only", "Clear scope, no ambiguity",
         "None", "Acceptable if coverage is not required"],
    ], [38 * mm, 40 * mm, 46 * mm, 26 * mm, kit.W - 150 * mm]))
    f.append(Spacer(1, 4 * mm))

    f.append(P("7. Decision required", "h1"))
    f.append(P("The sponsor must choose A, B, or C. Option B requires a written amendment to the zero-key policy, "
               "naming the single channel, the token custody owner, the rotation schedule, and the approved use "
               "case. Engineering will not proceed on B without that amendment."))

    f.append(P("8. Limitations of this brief", "h1"))
    f += kit.bullets([
        "No live platform response has been observed from the build environment. Live behaviour must be "
        "confirmed on the operator's machine.",
        "The Page Public Content Access approval is an owner statement, not a verified fact.",
        "Platform policies and API versions change. Figures in this brief reflect December 2026 documentation.",
    ])
    return f


if __name__ == "__main__":
    br.build("ENGN-F1-Boss-Brief.pdf", "ENGN-F1 Boss Brief", cover(), body())
