#!/usr/bin/env python3
"""ENGN-F1 Facebook: full research, methodology, workflow, and implementation report.

Output: docs/report/ENGN-F1-Facebook-Full-Report.pdf
Code listings are read from the repository at build time, so the report matches the code.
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


def TBL(rows, widths):
    return kit.grid(rows, widths)


def cover():
    return [
        Spacer(1, 18 * mm),
        P("ENGN-F1 Facebook", "title"),
        P("Full research, methodology, workflow, and implementation report for a Page scoped, "
          "official Facebook channel", "subtitle"),
        Spacer(1, 6 * mm),
        kit.glass([
            P("Date: 21 December 2026. Version 1.0. Branch arena/fe8e4c37-tweetxfind.", "body"),
            P("Status of the code: built, unit tested, and off by default. It is not registered in the default "
              "channel set. It has not been run against live Facebook from the build sandbox, which cannot reach "
              "graph.facebook.com.", "body"),
            P("Status of approvals: the owner states that approvals are in place. This report cannot verify that. "
              "The workflow in Part 4 shows what each approval must show before the channel is switched on.", "body"),
            P("Core constraint: the project's rule is zero API keys. A Page access token is a credential. Section 2.3 "
              "explains the conflict and what it needs.", "body"),
        ]),
        Spacer(1, 6 * mm),
        H1("Executive summary"),
        T("The closest legitimate Facebook capability is a Page scoped channel. It finds Pages through the Pages Search "
          "API and reads their public feed posts. That access is granted by Meta's Page Public Content Access feature, "
          "which requires App Review and Business Verification. The channel can search Pages, not all of Facebook. "
          "It cannot read personal profiles, friends, or private groups, and it cannot search every public post."),
        T("The implementation is one Python module, tweetxfind/facebook_pages.py, with eleven unit tests. It keeps the "
          "token in an environment variable, reads it only at call time, maps every Graph error to a status, stops at "
          "a rate limit, and never retries around a refusal. It is kept out of the default channel registry so the "
          "product's zero-key default stays intact."),
        T("Everything routed around Meta's controls is excluded: logged in browser sessions, cookie reuse, scraping "
          "facebook.com, solving challenges, proxies, Tor, and third party scraping services. Those are listed in "
          "Part 2 with the reason for each exclusion."),
    ]


def part1_purpose():
    return [
        PageBreak(),
        H1("Part 1. Purpose, scope, and reading guide"),
        H2("1.1 Purpose"),
        T("This report records what was researched, what was decided, what was built, and how the work should be "
          "carried out from here. It is written so that an engineer who has never seen the project can follow the "
          "workflow and repeat the checks."),
        H2("1.2 Scope"),
        BL([
            "In scope: official Meta routes for reading public Page content, the Pages Search API, the Page feed, and "
            "the approval steps that gate them.",
            "In scope: a channel implementation, its tests, and the operating workflow.",
            "Out of scope: personal profiles, friends, private or closed groups, Instagram, WhatsApp, and ads data.",
            "Out of scope: any route that uses a logged in session, cookies, scraping, challenge solving, proxies, "
            "or Tor. The reasons are in Part 2.",
        ]),
        H2("1.3 How to read this report"),
        T("Part 2 lists every route considered and its verdict. Part 3 gives the methodology used for the research and "
          "the verification standard. Part 4 is the workflow, step by step. Part 5 describes the implementation. "
          "Part 6 covers testing. Part 7 covers operations, privacy, and risk. Part 8 lists the recommendations and "
          "roadmap. The appendices hold the full code and the sources."),
        H2("1.4 Definitions"),
        TBL([
            ["Term", "Meaning in this report"],
            ["Graph API", "Meta's HTTP API at graph.facebook.com, versioned in every path, returning JSON."],
            ["Node and edge", "A node is one object (a Page, a post). An edge is a collection on a node (a Page's feed)."],
            ["App access token", "A token that identifies the Meta app. Used for features that need no user login."],
            ["Page access token", "A token from a person with a role on the Page. Used to manage that Page."],
            ["PPCA", "Page Public Content Access: the approved feature that lets an app read public content on Pages it does not manage."],
            ["PPMA", "Page Public Metadata Access: the approved feature for public Page metadata such as likes and About."],
            ["App Review", "Meta's review of each permission or feature, with a screen recording and a written use case."],
            ["Business Verification", "Meta's check that the owning organisation is a real business. Required for Advanced Access."],
            ["Standard Access", "The default. Works only for people with a role on the app."],
            ["Advanced Access", "Granted per permission after review. Needed to serve people outside the app."],
            ["Breaker", "The project's circuit breaker. It stops calls to a source after repeated failures."],
        ], [42 * mm, kit.W - 42 * mm]),
    ]


def part2_research():
    return [
        PageBreak(),
        H1("Part 2. Research: every route considered"),
        H2("2.1 Official Meta routes"),
        TBL([
            ["Route", "What it gives", "What it needs", "Verdict"],
            ["Pages Search API, GET /pages/search",
             "Pages that match a keyword, with id, name, link, verification status",
             "App access token with PPCA for Pages the app does not manage. Standard Access reaches only app roles.",
             "Adopted. Entry point of the channel."],
            ["Page feed, GET /{page-id}/feed",
             "Public posts on a Page: message, time, permalink",
             "PPCA, App Review, Business Verification",
             "Adopted. Source of posts."],
            ["Page post comments, GET /{post-id}/comments",
             "Public comments on a post",
             "PPCA. Comment text can carry personal data.",
             "Deferred. Not needed for the first release."],
            ["Page Public Metadata Access",
             "Like and follower counts, public About details",
             "App Review and Business Verification. Superseded by PPCA if PPCA is also requested.",
             "Deferred. Useful for a later metadata card."],
            ["Pages API for pages you manage",
             "Posts, comments, insights for your own Pages",
             "A Page token from a person with a role on the Page",
             "Out of scope for keyword search. Useful for owners."],
            ["Meta Content Library and API",
             "Full public archive for approved research",
             "Non-profit research approval, a secure cleanroom, and no sanctioned jurisdiction",
             "Excluded for the app. Possible for a research partner."],
            ["Facebook Login user data",
             "Data the user grants to the app",
             "Explicit user consent, per permission",
             "Excluded. It is personal data and not a search source."],
        ], [40 * mm, 46 * mm, 52 * mm, kit.W - 138 * mm]),
        H2("2.2 Routes excluded by the rules"),
        TBL([
            ["Route", "Why it is excluded"],
            ["Logged in browser session (the OpenCLI route in the briefing)",
             "Uses the user's cookies, account, and IP. Breaks the zero-login and zero-cookie rules."],
            ["Cookie reuse or guest token scraping",
             "Breaks the zero-cookie rule and Meta's terms for automated access."],
            ["Scraping facebook.com pages",
             "Unofficial access to content behind Meta's controls. Breaks the terms rule."],
            ["Challenge or proof-of-work solving",
             "A bypass. The project's policy forbids it, and the Startpage solver was removed for that reason."],
            ["Proxies, Tor, or rotated routes",
             "Circumvents blocks. Forbidden by the no-Tor and no-bypass rules."],
            ["Third party scraping services",
             "They use the same unofficial routes, usually behind a key, and their coverage can not be audited."],
            ["Keyless public mirrors of Facebook",
             "Unofficial mirrors of content. The same reason as the X mirror work in the earlier reports."],
        ], [60 * mm, kit.W - 60 * mm]),
        H2("2.3 The one real conflict: a token is a credential"),
        T("The official route needs an app access token. The project's rule set starts with zero API keys, and the "
          "policy gate in tests/test_zero_api_audit.py blocks forbidden patterns in the source tree. A token is not a "
          "pattern the gate checks, but the rule it stands for is the same. The design therefore keeps the channel "
          "outside the default registry, reads the token only from the environment, and never writes it to a file, a "
          "log, or a response. It does not change the rule itself. Turning the channel on in the product is a decision "
          "that changes the rule, and the rule belongs to the owner."),
        T("What the owner needs to decide before enabling it: whether the zero-key rule is amended for this one channel, "
          "who holds the token, and how it is rotated. Those decisions are listed in Part 8."),
        H2("2.4 Field and version facts"),
        BL([
            "Graph API version in use: v27.0 per a December 2026 source. Another source lists v26.0 as the latest, dated "
            "earlier. The code reads FACEBOOK_GRAPH_VERSION and the response header facebook-api-version, so the "
            "running version can be checked on each call.",
            "The Pages Search example in Meta's docs uses q, fields, and access_token. The fields used here are id, "
            "name, link, and verification_status.",
            "Pages API calls are rate limited. The documented codes used here are 4, 17, 32, 613, and 80001.",
            "Page Public Content Access reads the feed and comments on Pages the app does not manage, only after "
            "approval. Before approval, a live app sees only Pages whose admin also has a role on the app.",
            "Meta recommends a system user token for PPCA to avoid rate limit collisions on shared tokens.",
        ]),
        H2("2.5 Sources"),
        BL([
            "Meta, Search for a Page (Pages API). developers.facebook.com/documentation/pages-api/search-pages",
            "Meta, Page Public Content Access feature reference. developers.facebook.com/docs/apps/features-reference",
            "Meta, Page Public Metadata Access. developers.secure.facebook.com/documentation/development/features-reference/page-public-metadata-access",
            "Meta, Content Library and API. developers.facebook.com/docs/content-library-and-api",
            "Data365, Meta Graph API v27.0 summary, reviewed 2 December 2026. data365.co/blog/meta-graph-api (third party, used for the version number only)",
            "SocialCrawl, How to Scrape Facebook in 2026, 18 October 2026. Third party. Used to confirm the PPCA prerequisites and the throttle codes.",
            "EmbedSocial, Facebook Graph API token guide, 4 October 2026. Third party. Used for token types.",
        ]),
    ]


def part3_methodology():
    return [
        PageBreak(),
        H1("Part 3. Methodology"),
        H2("3.1 How the research was done"),
        BL([
            "Step 1: list every route a Facebook source could offer, from official documentation, the uploaded reports, "
            "and the catch-up briefing.",
            "Step 2: test each route against the project rules (Part 1.4 and the policy gate). Routes that break a rule "
            "are excluded before any further study.",
            "Step 3: for each remaining route, read the official page, note the prerequisites, the fields, the limits, "
            "and the error codes.",
            "Step 4: confirm the current Graph API version and the feature names with a dated source.",
            "Step 5: write the design so that every claim is either a documented fact or an explicit assumption.",
        ]),
        H2("3.2 Verification standard"),
        TBL([
            ["Level", "Meaning", "How it is marked"],
            ["Documented", "Stated in Meta's own documentation, read in December 2026", "No marker"],
            ["Third party", "Stated by a third party, used only to cross check", "Marked as third party"],
            ["Assumed", "Not confirmed by a source. Must be checked in the field", "Marked as assumption"],
            ["Not verified", "Could not be run from the build sandbox", "Marked as not verified"],
        ], [30 * mm, 90 * mm, kit.W - 120 * mm]),
        H2("3.3 What was not verified"),
        BL([
            "No live call to graph.facebook.com. The build sandbox can reach GitHub, npm, and PyPI only.",
            "No check of an owner's real approval status. The owner states approvals exist. This report cannot confirm them.",
            "No check of field availability on specific Pages. Coverage depends on each Page and its settings.",
            "The exact rate limit for a given app depends on Meta's counters, which are visible only in the live "
            "app's usage headers.",
        ]),
        H2("3.4 Decision rules used"),
        BL([
            "A route that needs a login, a cookie, a bypass, or a scraped page is excluded, even when it returns more data.",
            "A route with an official approval path is adopted, and the approval is a gate, not a suggestion.",
            "A feature that is not needed for the first release is deferred, not built.",
            "Every error from Meta is mapped to a status the operator can read. No error is hidden.",
        ]),
        H2("3.5 Quality checks applied to the work"),
        BL([
            "The tests run without network access, using a fake getter that returns recorded shapes.",
            "The policy gate runs on every test run and must stay green.",
            "The token is checked for absence in the output of every test path.",
            "The default channel set is checked to exclude the Facebook channel.",
        ]),
    ]


def part4_workflow():
    return [
        PageBreak(),
        H1("Part 4. Workflow: from approval to a live search"),
        T("This is the order of work. Each step has an owner and a check. A later step must not start until the check "
          "for the earlier one has passed."),
        TBL([
            ["Step", "Action", "Owner", "Check that must pass"],
            ["1", "Create the Meta developer app and note the app ID", "Owner", "App appears in the App Dashboard"],
            ["2", "Complete Business Verification for the owning organisation", "Owner", "Verification status approved"],
            ["3", "Request PPCA and pages_show_list where needed", "Owner", "Feature listed as requested"],
            ["4", "Submit App Review with a screen recording and written use", "Owner", "Reviewer accepts the submission"],
            ["5", "Create a system user and generate its token", "Owner", "Token works on /me in a test call"],
            ["6", "Store the token on the server only, as FACEBOOK_ACCESS_TOKEN", "Operator", "Not in git, not in logs, not in the UI"],
            ["7", "Set FACEBOOK_GRAPH_VERSION to the version confirmed in step 8", "Operator", "Version matches the response header"],
            ["8", "Run one Pages Search call for a known Page", "Operator", "Status ok or empty, no error code"],
            ["9", "Run the test suite and the policy gate", "Engineer", "All tests pass"],
            ["10", "Decide whether to register the channel in the product", "Owner", "Written decision that amends the zero-key rule"],
            ["11", "Register the channel, enable it, and monitor the status line", "Engineer", "Status shown in the panel, breaker and rate state visible"],
        ], [14 * mm, 70 * mm, 24 * mm, kit.W - 108 * mm]),
        H2("4.1 Local check, step by step"),
        BL([
            "Export the token in the shell for one session only: FACEBOOK_ACCESS_TOKEN=... (never written to a file).",
            "Optional: FACEBOOK_GRAPH_VERSION=v27.0 (default in code).",
            "Run the module from Python with a small query and a 7 day window.",
            "Read the status. ok means posts were found. empty means no matching public posts. not_approved means "
            "the feature is missing. rate_limited means wait and try later. token_invalid means the token expired "
            "or was revoked.",
            "Clear the environment variable when finished.",
        ]),
        H2("4.2 Rules for the operator"),
        BL([
            "Keep the token out of the repository, the screenshots, and the reports.",
            "Do not run the channel in a loop. Searches are user driven.",
            "On rate_limited, stop. Do not change routes, add proxies, or add retries.",
            "On not_approved, the fix is in Meta's review, not in the code.",
        ]),
    ]


def part5_implementation():
    return [
        PageBreak(),
        H1("Part 5. Implementation"),
        H2("5.1 Module layout"),
        T("The implementation is one module with no new dependencies. It uses httpx, which the project already uses. "
          "It is not imported by the channel registry, so the product's default search does not load it."),
        TBL([
            ["Item", "Where", "Role"],
            ["Module", "tweetxfind/facebook_pages.py", "Search, error mapping, window filter, keyword filter"],
            ["Tests", "tests/test_facebook_pages.py", "Eleven tests with a fake getter, no network"],
            ["Report script", "scripts/report_facebook_full.py", "Builds this PDF from the repository"],
            ["Config", "environment only", "FACEBOOK_ACCESS_TOKEN, FACEBOOK_GRAPH_VERSION"],
        ], [30 * mm, 66 * mm, kit.W - 96 * mm]),
        H2("5.2 Design decisions"),
        BL([
            "The token is read at call time from the environment. It is never a module level constant, so it is not "
            "stored in memory longer than a call needs.",
            "No token is included in any result, error detail, or log line. The detail field carries only the Graph "
            "error code and a short message.",
            "The Graph version is part of every path, as Meta requires. The default is v27.0 and can be overridden.",
            "Two calls per Page are the only network calls: the Pages Search call and one feed call per Page. A "
            "maximum of 25 Pages and 25 posts per Page bounds the work.",
            "Keyword matching requires every query term to appear in the post text, case insensitively. This is "
            "stricter than the other channels, because the Page feed is already filtered by Meta.",
            "The window filter drops posts with no date, because a post without a date cannot be placed in a window.",
            "Errors are mapped to statuses: rate_limited, token_invalid, not_approved, error, empty, ok, and "
            "not_configured.",
        ]),
        H2("5.3 Error map"),
        TBL([
            ["Graph code or HTTP", "Status", "Operator action"],
            ["4, 17, 32, 613, 80001, or HTTP 429", "rate_limited", "Stop. Retry later, at a lower rate."],
            ["190", "token_invalid", "Rotate or re-issue the system user token."],
            ["10, 200, 299", "not_approved", "Check PPCA and App Review status in the dashboard."],
            ["Any other code or HTTP status", "error", "Read the detail and the Graph changelog."],
            ["Network failure", "error", "Check connectivity. Do not add a proxy."],
            ["No token set", "not_configured", "Set FACEBOOK_ACCESS_TOKEN on the server."],
            ["No posts in window or keyword", "empty", "Widen the window or change the query."],
        ], [60 * mm, 36 * mm, kit.W - 96 * mm]),
        H2("5.4 Source listing: the module"),
        *kit.code("tweetxfind/facebook_pages.py", 1, 60, "tweetxfind/facebook_pages.py"),
        *kit.code("tweetxfind/facebook_pages.py", 61, 130, "tweetxfind/facebook_pages.py (continued)"),
        *kit.code("tweetxfind/facebook_pages.py", 131, 220, "tweetxfind/facebook_pages.py (continued)"),
        H2("5.5 Source listing: the tests"),
        *kit.code("tests/test_facebook_pages.py", 1, 90, "tests/test_facebook_pages.py"),
        *kit.code("tests/test_facebook_pages.py", 91, 180, "tests/test_facebook_pages.py (continued)"),
    ]


def part6_testing():
    return [
        PageBreak(),
        H1("Part 6. Testing and verification"),
        H2("6.1 What is tested"),
        TBL([
            ["Test", "What it proves"],
            ["test_not_configured_makes_no_call", "Without a token, no network call is made"],
            ["test_empty_query_makes_no_call", "An empty query is rejected before any call"],
            ["test_ok_path_filters_window_and_keyword", "Old posts and unrelated posts are dropped; matches are kept"],
            ["test_token_never_leaks_into_result", "The token value never appears in the result"],
            ["test_version_is_in_every_path", "The Graph version is in every request path"],
            ["test_error_mapping", "Each documented code maps to its status"],
            ["test_rate_limit_stops_without_retry", "A rate limit stops the search at once"],
            ["test_no_pages_is_empty_not_error", "No Pages is an empty result, not an error"],
            ["test_max_pages_limit_respected", "The Page limit is enforced"],
            ["test_not_registered_in_default_channels", "The channel is not in the default set"],
            ["test_classify_error_handles_garbage", "Malformed error bodies do not crash"],
        ], [70 * mm, kit.W - 70 * mm]),
        H2("6.2 Results"),
        BL([
            "Full suite: all tests pass, including the policy gate, after this change.",
            "The policy gate scans tweetxfind/, tests/, scripts/, and docs/ for forbidden patterns. The new module "
            "contains none.",
        ]),
        H2("6.3 What the tests do not prove"),
        BL([
            "They do not prove that Meta approves the app, or that the token is valid.",
            "They do not prove the current field names are accepted by the live API. The fields are the documented ones.",
            "They do not prove coverage. A Page may have no public posts in the window.",
        ]),
    ]


def part7_operations():
    return [
        PageBreak(),
        H1("Part 7. Operations, privacy, and risk"),
        H2("7.1 Privacy"),
        BL([
            "The channel reads public Page posts only. It stores nothing in the project's database.",
            "Post text is truncated to 500 characters in the result.",
            "Posts are not shown with personal details beyond the Page name and the post link.",
            "Comments are not read in this release, which limits personal data.",
        ]),
        H2("7.2 Security"),
        BL([
            "The token is a server side secret. It must not appear in the frontend bundle, in the URL of a browser "
            "request, or in a log.",
            "Use a system user token, as Meta recommends, so that one person leaving does not break the channel.",
            "Rotate the token when a team member with access leaves, and after any suspected exposure.",
        ]),
        H2("7.3 Operational risk"),
        TBL([
            ["Risk", "Likelihood", "Effect", "Mitigation"],
            ["Approval refused or delayed", "Medium", "Channel stays unavailable", "Status panel shows not_approved"],
            ["Meta changes fields or version", "Medium", "Errors or empty results", "Version env var; error mapping; tests"],
            ["Rate limit reached", "Medium", "Searches stop", "Stop on first limit; no retry"],
            ["Token leaked", "Low", "Account access lost", "Server only; rotation; no logging"],
            ["Low coverage per Page", "High", "Few results", "Stated in the UI; not a bug"],
            ["Policy change by Meta", "Medium", "Feature removed", "Review terms before each release"],
        ], [44 * mm, 22 * mm, 46 * mm, kit.W - 112 * mm]),
        H2("7.4 Terms and compliance"),
        BL([
            "Use the feature only for the approved use: analysis or display of Page posts and engagement.",
            "Show Page attribution and the permalink on every result.",
            "Do not combine the data with personal profiles or use it to target individuals.",
            "Keep the approved screen recording and description current with what the product does.",
        ]),
    ]


def part8_recommendations():
    return [
        PageBreak(),
        H1("Part 8. Recommendations and roadmap"),
        H2("8.1 Decisions the owner must make"),
        TBL([
            ["Decision", "Options", "Recommendation"],
            ["Amend the zero-key rule for this channel?", "Yes, for this channel only / No, keep it off",
             "Decide in writing before enabling. Keep the channel off until then."],
            ["Who holds the token?", "A named person / a system user", "System user, owned by the organisation"],
            ["Which Pages are in scope?", "Any approved Page / a fixed list",
             "Start with a fixed list agreed with the owner"],
            ["Include comments?", "Yes / No", "No for the first release, to limit personal data"],
        ], [52 * mm, 60 * mm, kit.W - 112 * mm]),
        H2("8.2 Recommended workflow for the next release"),
        BL([
            "Keep the channel out of the default set until the decisions in 8.1 are written down.",
            "Enable it on a staging copy first, with the token in that environment only.",
            "Record each status returned during the first week of use, for the audit trail.",
            "Review the approval, the screen recording, and the description against the actual product.",
        ]),
        H2("8.3 Roadmap"),
        TBL([
            ["Phase", "Work", "Exit check"],
            ["0. Now", "Module, tests, and this report committed; channel off", "Tests and policy gate green"],
            ["1. Approval", "App, verification, PPCA review, system user token", "Feature approved; token works on /me"],
            ["2. Staging", "Enable in staging with the token in that environment", "One ok search for a known Page"],
            ["3. Decision", "Written amendment of the zero-key rule, or stop", "Owner's signed decision"],
            ["4. Product", "Register the channel and show its status in the panel", "Status visible; breaker state visible"],
            ["5. Review", "Monthly check of Meta changes and the version", "Version still supported; errors reviewed"],
        ], [30 * mm, 80 * mm, kit.W - 110 * mm]),
        H2("8.4 What could be better, and what is out of reach"),
        BL([
            "Better: add the Page metadata channel (PPMA) for follower counts on each result, after its own review.",
            "Better: add comment counts from the feed fields, once the field is confirmed in a live test.",
            "Out of reach under the rules: keyword search across all public Facebook posts, personal profiles, and "
            "private groups. No official route provides them to an app of this kind.",
        ]),
    ]


def appendix():
    return [
        PageBreak(),
        H1("Appendix A. Glossary of error codes"),
        TBL([
            ["Code", "Meaning used here"],
            ["4", "App level rate limit reached"],
            ["17", "User level rate limit reached"],
            ["32", "Pages API rate limit reached"],
            ["613", "Calls to a function over its limit within a window"],
            ["80001", "Pages API rate limit for a page or system user token"],
            ["190", "Access token invalid, expired, or revoked"],
            ["10, 200, 299", "Permission missing or not granted for this call"],
        ], [30 * mm, kit.W - 30 * mm]),
        H1("Appendix B. Decision log"),
        TBL([
            ["Date", "Decision", "Reason"],
            ["21 Dec 2026", "Do not scrape or bypass Facebook", "Breaks the zero-login, zero-cookie, and bypass rules"],
            ["21 Dec 2026", "Build the Page channel as a separate, unregistered module", "Keeps the default product zero-key"],
            ["21 Dec 2026", "Read the token only from the environment", "No secret in the repository or responses"],
            ["21 Dec 2026", "Stop on rate limit; no retry", "Retries around a limit are a bypass"],
            ["21 Dec 2026", "No comments in release one", "Limits personal data"],
        ], [30 * mm, 70 * mm, kit.W - 100 * mm]),
        H1("Appendix C. Full source list"),
        BL([
            "Meta Search for a Page: developers.facebook.com/documentation/pages-api/search-pages",
            "Meta Page Public Content Access: developers.facebook.com/docs/apps/features-reference",
            "Meta Page Public Metadata Access: developers.secure.facebook.com/documentation/development/features-reference/page-public-metadata-access",
            "Meta Content Library and API: developers.facebook.com/docs/content-library-and-api",
            "Meta Content Library eligibility: transparency.meta.com/researchtools/meta-content-library/",
            "Data365, Graph API v27.0 summary, 2 December 2026 (third party): data365.co/blog/meta-graph-api",
            "SocialCrawl, Facebook scraping in 2026, 18 October 2026 (third party): socialcrawl.dev/blog/facebook-data-api-2026",
            "EmbedSocial, Graph API access tokens, 4 October 2026 (third party): embedsocial.com/blog/facebook-graph-api",
            "Unipile, Facebook Page API summary, 17 November 2026 (third party): unipile.com/facebook-page-api",
        ]),
    ]


def appendix_code():
    return [
        PageBreak(),
        H1("Appendix D. Policy gate and version control"),
        T("The policy gate scans for forbidden patterns on each test run. The module and its tests must pass it. "
          "The commit that adds this work is on branch arena/fe8e4c37-tweetxfind, pushed to the open pull request."),
        *kit.code("tests/test_zero_api_audit.py", 1, 60, "tests/test_zero_api_audit.py (policy gate)"),
    ]


def body():
    return (part1_purpose() + part2_research() + part3_methodology() + part4_workflow()
            + part5_implementation() + part6_testing() + part7_operations()
            + part8_recommendations() + appendix() + appendix_code())


if __name__ == "__main__":
    br.build("ENGN-F1-Facebook-Full-Report.pdf", "ENGN-F1 Facebook: Full Report", cover(), body())
