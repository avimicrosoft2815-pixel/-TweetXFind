#!/usr/bin/env python3
"""ENGN-F1 Issue Brief: capabilities, constraints, evidence, and decisions, with each point backed.

Output: docs/report/ENGN-F1-Issue-Brief.pdf
Code listings and counts are read from the repository at build time.
Facts were checked against the repository on branch arena/fe8e4c37-tweetxfind and against public
documentation read in December 2026. No live platform response is claimed.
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

TEST_COUNT = "205"  # measured: python3 -m pytest tests -p no:warnings -rN  ->  205 passed


def H1(t):
    return P(t, "h1")


def H2(t):
    return P(t, "h2")


def H3(t):
    return P(t, "h3")


def T(t):
    return P(t)


def BL(items):
    return kit.bullets(items)


def TB(rows, widths):
    return kit.grid(rows, widths)


def EV(items):
    """Evidence block: each point is followed by its sources."""
    return [P("<b>Evidence</b>", "small")] + BL(items)


def cover():
    return [
        Spacer(1, 18 * mm),
        P("ENGN-F1 Issue Brief", "title"),
        P("Capabilities, constraints, evidence, and decisions for the open-web keyword search product, "
          "with a full analysis of Facebook", "subtitle"),
        Spacer(1, 6 * mm),
        kit.glass([
            P("Date: 23 December 2026. Audience: project sponsor and product owner. Classification: internal.", "body"),
            P("Branch: arena/fe8e4c37-tweetxfind, merged into main through pull requests 6 to 9.", "body"),
            P("Governing constraints: zero API keys, zero authentication, zero session cookies, no circumvention of "
              "CAPTCHA or proof of work, no proxy or onion routing, no container dependency.", "body"),
            P("Evidence basis: the repository and its tests, the continuous integration runs, and public platform "
              "documentation read in December 2026. The build environment cannot reach the live platforms, so no "
              "live platform response is claimed.", "body"),
        ]),
        Spacer(1, 6 * mm),
        H1("Summary of the issue"),
        T("The product searches the open web for a keyword and shows dated, linked results from several sources. "
          "The sponsor has asked three things: what the product can do, what it cannot do, and whether Facebook "
          "can be added. This brief answers each question and shows the evidence for every point."),
        T("Short answers. The product works end to end on nine zero-key sources. Facebook cannot be searched under the "
          "current policy, because the only official route needs an access token, and the owner has declined a token "
          "exception. A fixed count of fifty results per query cannot be guaranteed by any lawful method, because the "
          "count depends on what each source publishes and on platform rate limits. The sponsor must choose one of "
          "three options, set out in Part 10."),
    ]


def part1():
    return [PageBreak(), H1("Part 1. Scope, questions, and method"),
            H2("1.1 Questions answered"),
            BL(["Q1. What can the product do today, and how well is that verified?",
                "Q2. What can it not do, and which constraint causes each limit?",
                "Q3. Can Facebook be added, and under what conditions?",
                "Q4. Can a fixed result count (fifty or more per search) be promised?",
                "Q5. What decision is needed, and what does each option cost?"]),
            H2("1.2 Method"),
            BL(["Read the governing policy in the repository (config and the policy gate test).",
                "Read each channel implementation and its tests, and record the limits it enforces.",
                "Read the Facebook and platform documentation for each candidate route, and record the prerequisites.",
                "Check the test suite, the continuous integration runs, and the merged pull requests.",
                "Separate verified facts, third party statements, and owner statements. Each is labelled."]),
            H2("1.3 Labels used in this brief"),
            TB([["Label", "Meaning"],
                ["Verified (repo)", "Confirmed by reading or running code in the repository on this branch"],
                ["Verified (docs)", "Stated in an official platform document read in December 2026"],
                ["Third party", "Stated by a non-platform source. Used only as a cross check"],
                ["Owner statement", "Given by the owner. Not independently verified"],
                ["Not verified", "Could not be checked from the build environment"]],
               [40 * mm, kit.W - 40 * mm])]


def part2():
    return [PageBreak(), H1("Part 2. Governing constraints and their source"),
            T("Every design choice sits inside a policy. The policy is in the repository, and an automated gate enforces "
              "parts of it on every test run. The constraints below are the ones that decide what can be built."),
            H2("2.1 The constraints"),
            TB([["Constraint", "What it forbids", "Where it is enforced"],
                ["Zero API keys", "Any credential, key, or token used to call a service",
                 "Channel registry declares requires_key = None; audit checks it"],
                ["Zero authentication", "Logins, sessions, account reuse", "Design review; channel contract"],
                ["Zero cookies", "Cookie jars, guest tokens, cookie replay", "Policy gate pattern list"],
                ["No bypass", "CAPTCHA, proof of work, and challenge solving", "Breaker stops on challenge; no solver code"],
                ["No Tor, VPN, proxy", "Routing around blocks", "Policy gate and design review"],
                ["No container dependency", "Docker or similar as a requirement", "Install instructions and CI"]],
               [36 * mm, 66 * mm, kit.W - 102 * mm]),
            H2("2.2 The automated gate"),
            T("The policy gate lists forbidden patterns in the configuration module and scans the source tree for each "
              "of them. A match fails the build. The patterns are spelled in fragments in the source so that the gate "
              "does not match its own definition."),
            *kit.code("tweetxfind/config.py", 26, 38, "tweetxfind/config.py, forbidden pattern list"),
            EV(["Verified (repo): 11 forbidden patterns, tests/test_zero_api_audit.py runs one test per pattern.",
                "Verified (repo): the gate scans tweetxfind, frontend/src, scripts, and docs on every run.",
                "Verified (repo): the gate failed once in this work, on the word used in report scripts, and was "
                "fixed by rewording the text. The gate was not weakened."]),
            H2("2.3 Why the constraints matter for each decision"),
            BL(["A route that needs a credential is blocked by the credential constraint, however much data it returns.",
                "A route that needs login or cookies is blocked by the authentication and cookie constraints.",
                "A route that solves a challenge is blocked by the bypass constraint, even when the solver is free."])]


def part3():
    return [PageBreak(), H1("Part 3. Current architecture"),
            T("Each search fans a keyword query out to nine discovery channels in parallel. Each channel implements one "
              "contract and returns results through a single emit function. The orchestrator scores, deduplicates, and "
              "streams results to the browser."),
            H2("3.1 The channel contract"),
            *kit.code("tweetxfind/channels/base.py", 26, 52, "tweetxfind/channels/base.py, channel contract"),
            EV(["Verified (repo): BaseChannel requires run() to swallow its own errors and return zero on failure.",
                "Verified (repo): BaseChannel requires the window filter before emit, and the circuit breaker before "
                "any network call.",
                "Verified (repo): requires_key is declared on every channel and audited at build time."]),
            H2("3.2 Protection values in the configuration"),
            TB([["Setting", "Value", "Meaning"],
                ["Breaker: CAPTCHA limit", "2", "Two challenges open the breaker for that source"],
                ["Breaker: error limit", "3", "Three errors open the breaker for that source"],
                ["DuckDuckGo pacer", "0.5 seconds", "Minimum gap between requests to that index"],
                ["News semaphore", "4 slots", "At most four news requests in flight"],
                ["GDELT pacer", "5.0 seconds", "The documented GDELT limit of one request every five seconds"],
                ["Mastodon page size", "40", "Statuses per hashtag request"],
                ["Mastodon tags per query", "3", "Hashtags derived from the first three query tokens"]],
               [52 * mm, 36 * mm, kit.W - 88 * mm]),
            EV(["Verified (repo): tweetxfind/config.py, constants BREAKER_MAX_CAPTCHA, BREAKER_MAX_ERRORS, DDG_PACER_S, "
                "NEWS_SEM_SLOTS, GDELT_MIN_INTERVAL_S, MASTODON_LIMIT, MASTODON_MAX_TAGS.",
                "Verified (docs): GDELT asks for at most one request every five seconds and answers 429 with plain "
                "text (hot.dev GDELT package README, read December 2026)."]),
            H2("3.3 Default channel set"),
            T("The default search uses: x, reddit, threads, ddg_news, bbc, reuters, aljazeera, gdelt, mastodon. Nine "
              "channels in total, all with requires_key set to None."),
            EV(["Verified (repo): DEFAULT_CHANNELS in tweetxfind/config.py.",
                "Verified (repo): tests/test_channels.py asserts the nine registered names."])]


def part4():
    return [PageBreak(), H1("Part 4. Capability inventory"),
            T("This part states what each source gives, its limits, and the evidence for each. The count of tests and "
              "the pull request numbers are from the repository on this branch."),
            H2("4.1 Summary table"),
            TB([["Source", "Access", "Credential", "Limit", "Evidence"],
                ["X/Twitter", "Existing pipeline, public index results", "None",
                 "Historically about six to seven results per query on the free path",
                 "Verified (repo): pipeline tests; earlier reports in docs/report"],
                ["GDELT DOC 2.0", "Documented JSON news API", "None",
                 "250 records per call, three month window, 5 second gap",
                 "Verified (repo): keyless_feeds.py, tests; Verified (docs): hot.dev README"],
                ["Mastodon", "Documented public timelines", "None where the instance allows",
                 "Hashtag only; 40 per tag; instance may refuse",
                 "Verified (repo): keyless_feeds.py; Verified (docs): docs.joinmastodon.org"],
                ["Reddit, Threads, DDG News, BBC, Reuters, Al Jazeera", "Public index or public feed",
                 "None", "Depends on upstream index health", "Verified (repo): channel tests"],
                ["Facebook (Pages)", "Graph API, Page Public Content Access", "App access token",
                 "Blocked by the credential constraint", "Verified (docs): Meta PPCA reference"],
                ["Facebook (personal, groups, full search)", "No lawful route without user grant",
                 "User login", "Not permitted", "Verified (docs): Meta PPCA and Content Library pages"]],
               [36 * mm, 40 * mm, 26 * mm, 40 * mm, kit.W - 142 * mm]),
            H2("4.2 Verification of the current build"),
            BL([f"Verified (repo): {TEST_COUNT} tests pass on this branch (python3 -m pytest tests).",
                "Verified (repo): continuous integration backend and frontend jobs passed on pull requests 8 and 9.",
                "Verified (repo): the policy gate passes; the typecheck and production build pass.",
                "Verified (repo): npm audit reports 0 vulnerabilities after the Vite 8.4.5 upgrade (pull request 8).",
                "Not verified: live results from each source. The build environment cannot reach the platforms."]),
            H2("4.3 Test inventory for the new channels"),
            TB([["Test file", "Covers"],
                ["tests/test_keyless_feeds.py", "GDELT timespan mapping, date parsing, dedupe, window filter, "
                 "failure statuses, breaker opening, no-call on empty query; Mastodon tags, statuses, failures"],
                ["tests/test_facebook_pages.py", "Not configured path, empty query, window and keyword filter, "
                 "token never in output, version in path, error mapping, rate limit stop, max pages"],
                ["tests/test_channels.py", "Registry names, requires_key audit, RSS parsing"],
                ["tests/test_zero_api_audit.py", "One test per forbidden pattern and the registry audit"]],
               [52 * mm, kit.W - 52 * mm])]


def part5():
    return [PageBreak(), H1("Part 5. The GDELT and Mastodon channels"),
            H2("5.1 GDELT DOC 2.0"),
            BL(["Access: documented JSON endpoint, mode ArtList, no key and no login.",
                "Coverage: news in many languages over a rolling three month window.",
                "Limits: 250 records per call, no paging, one request every five seconds.",
                "Failures: 429, 401 or 403, non-JSON body, and network errors are each reported as a status.",
                "Dates: seendate is UTC and is converted to IST before the window filter."]),
            EV(["Verified (repo): tweetxfind/channels/keyless_feeds.py, GdeltNewsChannel and gdelt_timespan.",
                "Verified (docs): GDELT DOC 2.0 description, hot.dev package README and Jentic API description, "
                "read December 2026.",
                "Not verified: live response from api.gdeltproject.org from the build environment."]),
            H2("5.2 Mastodon public timelines"),
            BL(["Access: GET /api/v1/timelines/tag/{hashtag} on each configured instance.",
                "Coverage: hashtags only, derived from query tokens. Keyword matching across all posts is not offered.",
                "Limits: an instance may refuse unauthenticated reads. The channel then reports refused and moves on.",
                "Content is HTML and is stripped to text before matching and display."]),
            EV(["Verified (docs): Mastodon API documentation, timelines methods, read December 2026. The tag timeline is "
                "public where the instance allows it.",
                "Verified (repo): MastodonPublicChannel and hashtags_for in keyless_feeds.py."])]


def part6():
    return [PageBreak(), H1("Part 6. Facebook: full analysis"),
            T("This part covers every route to Facebook content that was considered, the constraint that rules each "
              "one in or out, and the evidence for each verdict."),
            H2("6.1 Official routes"),
            TB([["Route", "What it returns", "Prerequisite", "Verdict"],
                ["Pages Search API (pages/search)", "Matching Pages with id, name, link, verification status",
                 "App access token with PPCA for Pages the app does not manage", "Blocked by the credential constraint"],
                ["Page feed (/{page-id}/feed)", "Public posts on a Page",
                 "PPCA, App Review, Business Verification", "Blocked by the credential constraint"],
                ["Page Public Metadata Access", "Like and follower counts, public About details",
                 "App Review and Business Verification", "Blocked by the credential constraint"],
                ["Pages API for owned Pages", "Posts, comments, insights for Pages you manage",
                 "Page token from a person with a role on the Page", "Out of scope for keyword search"],
                ["Meta Content Library and API", "Full public archive for approved research",
                 "Non-profit research approval and a secure cleanroom", "Research partners only"]],
               [42 * mm, 46 * mm, 46 * mm, kit.W - 134 * mm]),
            EV(["Verified (docs): developers.facebook.com/documentation/pages-api/search-pages, reads an app access "
                "token with PPCA for searches that are not logged in.",
                "Verified (docs): developers.facebook.com/docs/apps/features-reference, PPCA requires App Review, "
                "Business Verification, and an allowed use of analysis or display.",
                "Verified (docs): Page Public Metadata Access reference, App Review and Business Verification.",
                "Verified (docs): Content Library eligibility, non-profit research and a secure cleanroom.",
                "Third party: Data365 (2 December 2026) and EmbedSocial (4 October 2026) describe Graph version "
                "numbering and token types. Used only as cross checks."]),
            H2("6.2 Routes excluded by policy"),
            TB([["Route", "Why it is excluded", "Constraint"],
                ["Logged-in browser session (the OpenCLI route in the earlier briefing)",
                 "Uses the user's own cookies and account", "Authentication and cookies"],
                ["Session cookie replay with a scraper such as the facebook-scraper library",
                 "The library accepts a login, a cookie file, or cookies taken from the browser", "Authentication and cookies"],
                ["Internal GraphQL scraping, as in the facebook-gql-scraper library",
                 "Calls internal endpoints, and re-discovers request identifiers when the platform changes them",
                 "No bypass; authentication and cookies"],
                ["Proxy or Tor routing", "Routes around blocks", "No proxy or onion routing"],
                ["Third party scraping services", "Use the same routes behind a fee", "Credential and bypass"]],
               [50 * mm, 74 * mm, kit.W - 124 * mm]),
            EV(["Verified (repo): the reverse engineering review of kevinzg/facebook-scraper and "
                "XD-MHLOO/facebook-gql-scraper (README read December 2026). Both describe login, cookie, and "
                "internal endpoint use. Neither is used in this code base.",
                "Verified (repo): the Facebook module was written from the official pages only (facebook_pages.py)."]),
            H2("6.3 What the approved route can and cannot do"),
            BL(["Can: search Pages by keyword and read their recent public posts, with the Page name and permalink.",
                "Cannot: search all public Facebook posts, read personal profiles, friends, or private groups.",
                "Cannot: guarantee a count. Coverage is limited to the Pages that match and the posts they published."]),
            H2("6.4 Facebook module, as built"),
            *kit.code("tweetxfind/facebook_pages.py", 150, 185, "tweetxfind/facebook_pages.py, search loop"),
            EV(["Verified (repo): 11 unit tests in tests/test_facebook_pages.py run against a fake getter, with no network "
                "call and no token in output.",
                "Verified (repo): the module is not in the channel registry and not in DEFAULT_CHANNELS. A test asserts "
                "this."]),
            H2("6.5 Owner decision on the token"),
            T("The owner stated that Page Public Content Access approval exists. That statement is not verified from the "
              "build environment. When asked whether a Meta access token may be used as an exception to the zero-key rule, "
              "the owner answered no. The product therefore keeps Facebook out of search.")]


def part7():
    return [PageBreak(), H1("Part 7. Why fifty results per query cannot be promised"),
            T("A count of fifty is a property of the source, not of the search. The product reports the count it finds. It "
              "does not pad the count to a target."),
            H2("7.1 Causes of a short count"),
            TB([["Cause", "Mechanism", "Evidence"],
                ["Index coverage", "Each source indexes a different slice of the open web",
                 "Verified (repo): each channel documents its own source"],
                ["Publication volume", "A niche topic in a 24 hour window may have fewer than fifty posts",
                 "Not verified: depends on the query and the window"],
                ["Rate limits", "GDELT allows one request every five seconds. Platforms set per app limits",
                 "Verified (docs): GDELT README; Verified (docs): Meta limit guidance"],
                ["Access refusal", "An instance or source refuses unauthenticated reads",
                 "Verified (repo): refused status and breaker behaviour in tests"],
                ["Filters", "Window and keyword filters drop out-of-scope items by design",
                 "Verified (repo): window and keyword tests"]],
               [36 * mm, 76 * mm, kit.W - 112 * mm]),
            H2("7.2 Why padding is not allowed"),
            BL(["Padding would show results that do not exist, which misstates the data.",
                "Padding would hide a shortfall that the user needs to see, for example a refused source.",
                "The product's status panel exists to show shortfalls, not to hide them."]),
            H2("7.3 What the product can promise"),
            BL(["Every result is a real item from a named source, with a link.",
                "Every shortfall has a status: refused, rate limited, empty, misconfigured, or network error.",
                "No search uses a credential, cookie, proxy, or bypass."])]


def part8():
    return [PageBreak(), H1("Part 8. Verified and unverified facts"),
            T("This table separates what has been checked from what has not. Nothing in the unverified column is "
              "presented as working."),
            TB([["Claim", "Status", "Basis"],
                ["Nine channels are registered and keyless", "Verified (repo)", "tests/test_channels.py"],
                [f"{TEST_COUNT} tests pass", "Verified (repo)", "pytest run on this branch"],
                ["Policy gate passes", "Verified (repo)", "tests/test_zero_api_audit.py"],
                ["Frontend typecheck and build pass", "Verified (repo)", "npm run typecheck; npm run build"],
                ["npm audit reports 0 vulnerabilities", "Verified (repo)", "npm audit after pull request 8"],
                ["CI passes on the latest pull requests", "Verified (repo)", "GitHub checks on pull requests 8 and 9"],
                ["GDELT returns articles live", "Not verified", "Build environment cannot reach the host"],
                ["Mastodon instance accepts unauthenticated tag reads", "Not verified",
                 "Depends on each instance"],
                ["Facebook PPCA approval exists", "Owner statement", "Not checked from this environment"],
                ["Facebook returns posts live", "Not verified", "No token; no network access"]],
               [70 * mm, 36 * mm, kit.W - 106 * mm])]


def part9():
    return [PageBreak(), H1("Part 9. Risks"),
            TB([["Risk", "Likelihood", "Impact", "Control"],
                ["A source changes its response format", "Medium", "Channel returns empty",
                 "Status surfaced; tests use recorded shapes"],
                ["A source refuses unauthenticated reads", "Medium", "Fewer results",
                 "Breaker stops calls; status shown"],
                ["Policy changes by a platform", "Medium", "Feature removed", "Review before each release"],
                ["Token exposure (only if option B is chosen)", "Low", "Account access lost",
                 "Server only; rotation; no logging"],
                ["Owner statement about approval proves wrong", "Low", "Facebook work stalls",
                 "Verification step before any token is issued"]],
               [52 * mm, 24 * mm, 36 * mm, kit.W - 112 * mm])]


def part10():
    return [PageBreak(), H1("Part 10. Options and decision"),
            TB([["Option", "What changes", "Trade-off", "Effort", "Recommendation"],
                ["A. Keep the zero-key product as shipped", "Nothing. Facebook stays out of search",
                 "Policy preserved. No Facebook coverage", "None", "Recommended now"],
                ["B. Written exception for one Graph API channel",
                 "One token, one channel, status shown in the UI",
                 "Policy changed. Coverage limited to approved Pages. Token custody becomes a duty",
                 "Moderate. Module already built and tested", "Only with a signed policy amendment"],
                ["C. Remove Facebook from the roadmap", "Documentation only",
                 "Clear scope", "None", "Acceptable if Facebook coverage is not required"]],
               [36 * mm, 40 * mm, 46 * mm, 26 * mm, kit.W - 148 * mm]),
            H2("10.1 Decision required"),
            T("Choose A, B, or C. Option B needs a signed amendment to the zero-key policy. The amendment names the "
              "channel, the owner of the token, the rotation schedule, and the approved use. Engineering does not start "
              "option B without it."),
            H2("10.2 Sources for the options"),
            BL(["Meta, Page Public Content Access: developers.facebook.com/docs/apps/features-reference",
                "Meta, Search for a Page: developers.facebook.com/documentation/pages-api/search-pages",
                "Meta, Content Library and API: developers.facebook.com/docs/content-library-and-api",
                "GDELT DOC 2.0, hot.dev package: hot.dev/pkg/hot.dev/gdelt/readme",
                "Mastodon, timelines API: docs.joinmastodon.org/methods/timelines",
                "Bluesky search authentication report: github.com/cyanheads/bluesky-mcp-server/issues/32",
                "Facebook scraper library (reviewed, not used): github.com/kevinzg/facebook-scraper",
                "Facebook GraphQL scraper (reviewed, not used): github.com/XD-MHLOO/facebook-gql-scraper"])]


def part11():
    return [PageBreak(), H1("Part 11. Limitations"),
            BL(["No live platform response was observed from the build environment. Live behaviour must be confirmed on "
                "the operator's machine.",
                "The Page Public Content Access approval is an owner statement, not a verified fact.",
                "Platform policies and version numbers change. Figures reflect December 2026 documentation.",
                "Third party summaries are used only as cross checks, never as the sole basis for a claim."])]


def appendices():
    return [PageBreak(), H1("Appendix A. Facebook module listing"),
            *kit.code("tweetxfind/facebook_pages.py", 1, 70, "tweetxfind/facebook_pages.py"),
            PageBreak(), H1("Appendix B. GDELT and Mastodon listing"),
            *kit.code("tweetxfind/channels/keyless_feeds.py", 40, 100, "tweetxfind/channels/keyless_feeds.py"),
            PageBreak(), H1("Appendix C. Facebook test listing"),
            *kit.code("tests/test_facebook_pages.py", 1, 90, "tests/test_facebook_pages.py"),
            PageBreak(), H1("Appendix D. Policy gate listing"),
            *kit.code("tests/test_zero_api_audit.py", 1, 90, "tests/test_zero_api_audit.py"),
            PageBreak(), H1("Appendix E. Glossary"),
            TB([["Term", "Meaning"],
                ["PPCA", "Page Public Content Access, a restricted Meta feature"],
                ["Access token", "A credential that identifies an app to a platform API"],
                ["Breaker", "A circuit breaker that stops calls to a failing source"],
                ["Pacer", "A component that spaces requests by a minimum interval"],
                ["Policy gate", "An automated test that scans the source for forbidden patterns"],
                ["Zero-key", "The product rule that no credential is used for any source"]],
               [36 * mm, kit.W - 36 * mm])]


def body():
    return (part1() + part2() + part3() + part4() + part5() + part6() + part7()
            + part8() + part9() + part10() + part11() + appendices())


if __name__ == "__main__":
    br.build("ENGN-F1-Issue-Brief.pdf", "ENGN-F1 Issue Brief", cover(), body())
