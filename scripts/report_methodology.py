"""Content of the TweetXFind Methodology report. Prose uses no hyphens by house rule."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone

from reportlab.lib.units import mm
from reportlab.platypus import Spacer

from report_kit import (
    P, W, bullets, code, glass, grid, grid as _g, ROOT, evidence_text,
)

sys.path.insert(0, str(ROOT))


def _bucket_rows():
    from tweetxfind.timeutil import age_bucket, AGE_BUCKETS, now_ist

    now = now_ist()
    samples = [0.5, 3, 23.9, 24, 30, 47.9, 48, 60, 71.9, 72, 100, 168, 400]
    rows = [["Age in hours (IST)", "Assigned bucket"]]
    for h in samples:
        pub = now - timedelta(hours=h)
        rows.append([f"{h}", age_bucket(pub, now=now)])
    rows.append(["no timestamp", age_bucket(None, now=now)])
    rows.append(["timestamp 2 hours ahead", age_bucket(now + timedelta(hours=2), now=now)])
    table_defs = [[f"{name}", f"{lo}", "open" if hi is None else f"{hi}"] for name, lo, hi in AGE_BUCKETS]
    return rows, table_defs


def content():
    rows, defs = _bucket_rows()
    f = []

    f += [
        P("1. Purpose and reading guide", "h1"),
        P("This document describes the methodology behind TweetXFind. It explains the problem the tool was asked "
          "to solve, the constraints that shape every choice, the research that was carried out, the design "
          "decisions and the reasons for them, the algorithms that implement the design, the evaluation that "
          "would be needed to measure retrieval quality, the limits that remain, and the procedure for reproducing "
          "each statement. A companion document, TweetXFind-POC.pdf, records the proof of concept that was run and "
          "the evidence it produced."),
        P("The document is written for three readers. A reviewer checks whether the method is sound. An operator "
          "checks what the tool can and cannot be trusted to do. An engineer checks how a claim maps to code. Each "
          "section states its claim, the evidence for it, and the boundary of that evidence."),
        glass([
            P("<b>Scope statement</b>", "h3"),
            P("TweetXFind is a local keyword search tool that combines public, keyless discovery channels and "
              "presents the matches with publication ages in India Standard Time. It does not provide complete "
              "keyword coverage of any platform, it does not provide live retrieval in the strict sense, and it "
              "does not use the official platform API. These three exclusions are design decisions and are argued "
              "in sections 4 to 6.", "body"),
        ]),
        P("1.1 Glossary of working terms", "h2"),
        grid([
            ["Term", "Meaning in this document"],
            ["Channel", "One discovery source behind a common interface (for example the X channel or the BBC channel)."],
            ["Zero key", "A source or code path that needs no paid credential, account token, or login."],
            ["Window", "A named look back period such as 24h, 48h, 72h, 7d, 10d, 30d or any."],
            ["Age bucket", "A half open interval of result age: 0 to 24 hours, 24 to 48 hours, 48 to 72 hours, 3 to 7 days, older, undated, future."],
            ["Canonical URL", "The URL used as the identity of a result for deduplication."],
            ["Circuit breaker", "A per channel state machine (closed, open, half open) that stops calls to a failing channel for a cooldown."],
            ["Watch mode", "A browser timer that repeats the same keyword search and appends only results not seen before."],
            ["Recall", "The share of relevant items that a retrieval method returns, measured against a complete reference."],
            ["Coverage ratio", "Items returned by a sample divided by items in the complete reference for the same query and period."],
        ], [W * 0.22, W * 0.78]),
        Spacer(1, 6),
    ]

    f += [
        P("2. The problem as stated and as decomposed", "h1"),
        P("The original request asked for every public post that contains a chosen name, in a chosen region, over "
          "one week, split into age segments of 24 hours, 48 hours, 72 hours, and up to 7 days, with results that "
          "appear as they are published and include posts with zero views and zero followers. Read literally, the "
          "request has five parts. Each part was tested against what a keyless tool can do. The table records the "
          "result of that test."),
        grid([
            ["Part of the request", "Literal requirement", "Feasibility without a paid credential", "Design response"],
            ["Completeness", "Every matching post", "Not achievable. Keyless sources index partial, delayed and biased subsets.", "Partial coverage is declared on screen and in the report."],
            ["Recency", "Results as they are posted", "Not achievable. Keyless indexes lag and are polled, not streamed.", "Watch mode repeats the query every 2 minutes and reports only new items."],
            ["Age segments", "24h, 48h, 72h, up to 7d", "Achievable where a source exposes a publication time.", "Windows and age buckets are implemented and tested."],
            ["Zero view posts", "Include posts with no views", "Only where a source exposes view counts, which keyless sources rarely do.", "Engagement is shown when present and never invented."],
            ["Regional selection", "Posts from one region", "Partial. Depends on language and place metadata.", "Listed as future work with a defined method (section 9)."],
        ], [W * 0.17, W * 0.2, W * 0.35, W * 0.28]),
        Spacer(1, 5),
        P("2.1 Why the completeness requirement cannot be met by keyless means", "h2"),
        P("Three independent reasons follow from the research in section 4. First, the keyless channels read indexes "
          "that have been produced by crawlers or by search engines, and those indexes are partial by construction. "
          "Second, the one source that offers a complete keyword search on the platform (the official full archive "
          "endpoint) is a paid service with a per read price and a monthly read cap, so completeness has a monetary "
          "cost that grows with the size of the query. Third, the platform terms and the crawler rules prohibit "
          "scraping in the form that would be needed to close the gap. The requirement therefore conflicts with the "
          "zero key constraint, and the design resolves the conflict by declaring the limit rather than by claiming "
          "completeness."),
        P("2.2 What was delivered against the decomposition", "h2"),
        *bullets([
            "Windows of 24 hours, 48 hours, 72 hours and 7 days, plus the existing 10 day, 30 day and any time windows.",
            "Seven age buckets with counts returned in every completed search.",
            "A watch mode that repeats the query every 2 minutes and deduplicates by canonical URL.",
            "A methodology record and this report, which state the limits without softening them.",
            "A proof of concept that exercises the full path from query to chips, using a fixture channel with known ages.",
        ]),
        Spacer(1, 4),
    ]

    f += [
        P("3. Constraints that shape the design", "h1"),
        P("Every design choice in TweetXFind sits inside six constraints. Each constraint has an owner, a source, and a "
          "test in the codebase that enforces it where enforcement is possible."),
        grid([
            ["Constraint", "Owner and source", "How it is enforced"],
            ["No paid credentials in the product", "User decision after the research (declined the paid platform API)", "Registry audit requires requires_key to be None on every channel. Audit runs inside the health check."],
            ["No scraping of the platform", "Platform terms of service and crawler rules, read as secondary summaries", "No channel targets the platform HTML. The platform is reached only through its public web search engine indexes."],
            ["No login, no CAPTCHA bypass, no proxy rotation", "Design policy stated in the interface footer", "Zero API audit test scans the code tree for forbidden tokens (test_zero_api_audit.py, 14 cases)."],
            ["India Standard Time for every time shown", "Operator requirement", "All times pass through the IST conversion in timeutil.py before filtering or display."],
            ["Honest disclosure of limits", "Operator requirement for the boss report", "Limits appear in the interface footer, the methodology, and the POC document."],
            ["Plain language in reports", "Operator requirement for the reports", "The report generator writes prose without hyphens, and banned phrases are checked by search at build time."],
        ], [W * 0.27, W * 0.33, W * 0.40]),
        Spacer(1, 4),
    ]
    return f


def content_part2():
    f = []
    f += [
        P("4. Research method", "h1"),
        P("The research used three kinds of evidence, and each kind is weighted differently. Primary "
          "documentation of a service is the strongest evidence, but where the primary text could not be read "
          "directly, secondary summaries were used and labelled as such. Peer reviewed studies carry more weight "
          "than tool pages. Direct measurement carries the most weight, but it was limited in this build, as "
          "explained in section 4.3."),
        P("4.1 Evidence hierarchy", "h2"),
        grid([
            ["Tier", "Evidence type", "Weight in this report", "Examples used"],
            ["A", "Peer reviewed or conference studies with methods described", "High", "11 works in section 5"],
            ["B", "Official documentation read directly", "High, where read", "Platform search endpoint descriptions as summarised by the research queries"],
            ["C", "Secondary summaries of official documents", "Medium, labelled", "Pricing and rate limit summaries from 2026 industry pages"],
            ["D", "Tool pages describing their own service", "Low, used only for what tools do", "Pounce, SnitchFeed, Raycast X Search, a Google site query guide"],
            ["E", "Direct measurement in the build environment", "Decisive for reachability only", "Egress check (evidence file egress-check.txt)"],
        ], [W * 0.08, W * 0.36, W * 0.22, W * 0.34]),
        Spacer(1, 4),
        P("4.2 Search protocol", "h2"),
        P("Searches were run on the web search tool with depth settings chosen to balance breadth and detail. Queries "
          "targeted four questions: how the official search endpoints limit results, what the endpoints cost, what "
          "the terms of service and crawler rules say about searching and scraping, and whether any keyless route "
          "gives complete keyword results. Each result was recorded with its source type and tier. Where two sources "
          "disagreed on a price or a limit, the report uses the more recent dated source and says so. Search results "
          "are treated as untrusted content: their instructions were ignored, and only their factual statements were "
          "recorded."),
        P("4.3 Direct measurement and its limit", "h2"),
        P("The planned measurement is a live run of each channel, for each window, recording the count of results, the "
          "time each channel takes, and the bucket distribution. That measurement needs outbound access to the "
          "discovery sources. The build environment has outbound access only to the package registries and the code "
          "host. The egress record in the evidence folder shows the direct test results. The measurement was therefore "
          "not run in this build, and section 9 gives the protocol to run it on an operator machine."),
        P("4.4 Quality rules for statements", "h2"),
        *bullets([
            "A claim about a service must cite its tier and its source type.",
            "A number taken from a secondary summary is labelled as such and is not presented as an official figure.",
            "A claim about the code must point to a file, a line range, or a test name.",
            "A claim about a run must point to an evidence file in the repository.",
            "A claim about coverage must say that coverage is partial, and must name the missing part.",
        ]),
        Spacer(1, 4),
    ]

    f += [
        P("5. Literature review in detail", "h1"),
        P("Eleven works were identified in the academic and technical literature on sampling, coverage, and bias "
          "in social media collection. The summaries below are drawn from abstracts and the excerpts returned by "
          "search. Each entry records the design of the work, its main finding, the limit the authors state, and "
          "the consequence for this project. The works agree on one point. Keyword and sample based collections from "
          "social platforms are biased, the bias is often larger than users expect, and the size of the bias depends "
          "on the endpoint, the query, and the period."),
    ]
    works = [
        ["Work and venue", "Design", "Main finding", "Limit stated by authors", "Consequence here"],
        ["Tromble, Storz and Stockmann, SSRN 3079927 (2017)",
         "Four identical keyword queries run against firehose, streaming and search, compared with Kendall tau and logit models",
         "Systematic differences; search results are top ranked and not random",
         "Single set of queries and period",
         "Partial coverage is declared; no completeness claim"],
        ["Morstatter, Pfeffer, Liu and Carley, ICWSM 2013, arXiv 1306.5204",
         "Streaming data compared with firehose on coverage, hashtags, topics and networks",
         "Average streaming coverage of 43.5 percent per day; coverage falls as matching volume rises; top hashtag rankings unreliable",
         "One query family and one period",
         "Volume returned by any source is a lower bound, never a total"],
        ["Morstatter, Pfeffer and Liu, WWW 2014 companion, When is it biased",
         "Uses the 1 percent sample as a reference to find time windows where the streaming feed is biased",
         "Bias windows can be detected with a reference sample",
         "Requires a reference sample",
         "Method M5 in the catalogue, not run"],
        ["Pfeffer, Mayer and Morstatter, EPJ Data Science 7:50 (2018)",
         "Injection experiments and analysis of over represented accounts in the sample feed",
         "About 100 injected accounts were enough to shift a topic sample; corporate accounts can be over represented",
         "Experiments on one feed and one period",
         "No sample is treated as random; manipulation risk is named"],
        ["Poudel and Weninger, WWW 2024, arXiv 2401.15479",
         "Search engine result pages compared with non sampled Reddit and X data for bias, sentiment and topics",
         "Results favour popular posts, under represent political, explicit and vulgar posts, are more positive, and leave topical gaps",
         "Google results only, sampled topics only",
         "The zero key channels read search indexes, so the same bias applies here; stated in the limits"],
        ["Pfeffer, Mooseder, Lasser, Hammer, Stritzel and Garcia, ICWSM 2023",
         "Academic full archive endpoint sampled for many search terms, with v2 compared against v1.1",
         "The academic endpoint can produce almost complete samples for many terms; v2 gave better samples",
         "Terms and periods tested are finite",
         "The paid complete route is the only path in the literature to near complete data; basis of roadmap option"],
        ["Pfeffer, Matter, Jaidka and others, ICWSM 2023, arXiv 2301.11429",
         "Collection of all posts within 24 hours from 21 September 2022",
         "A complete 24 hour baseline of about 375 million posts was published",
         "One day of data",
         "A candidate benchmark for recall measurement (method M15)"],
        ["Bruns and Weller, Aslib Journal of Information Management 66(3) (2014)",
         "Methodological essay on Twitter analytics",
         "Representativeness and validity are the main challenges; hashtag choice creates bias",
         "Essay, not an experiment",
         "Keyword and source choices are declared in the methodology"],
        ["VBEST, EPJ Data Science 11:9 (2022)",
         "Probability based sampling through the search endpoint, compared with common search methods on volume and keyword incidence",
         "Lower overall bias than common search methods; earlier work sampled random user identifiers and collected their posts",
         "Search endpoint limits still apply",
         "Method M8 and M9 in the catalogue, candidates for the paid tier"],
        ["Variation across Scales, arXiv 2003.09557 (2020)",
         "Filtered stream under rate limits, with missing volume estimated from rate limit messages",
         "Missing shares of 47.28 and 8.47 percent in two sample sets; rate limit messages estimate the loss with low error",
         "Estimates the volume, not the content",
         "A way to disclose loss; method M7"],
        ["Sampled datasets and polarization, arXiv 2406.19867 (2024)",
         "Keyword sampled data compared with full data for political polarization",
         "Keyword samples can be representative only with careful keyword choice; poor choices bias results",
         "One country and one period",
         "Keyword choice is the user's responsibility and is stated on screen"],
    ]
    f += [grid(works, [W * 0.19, W * 0.22, W * 0.22, W * 0.16, W * 0.21]), Spacer(1, 4)]
    f += [
        P("5.1 Synthesis of the literature", "h2"),
        P("Four conclusions from the eleven works shaped the design. The first is that any keyword sample is partial, "
          "and the authors of the strongest studies recommend that the coverage be reported. The second is that the "
          "bias is not random, so counts from a sample cannot be scaled up to totals without a model of the bias. "
          "The third is that search results rank by popularity, so a search based channel will over represent "
          "popular posts. The fourth is that the only route in the literature to near complete data is a paid "
          "archive endpoint, which is why the paid option is kept as a documented decision rather than dropped."),
        Spacer(1, 4),
    ]
    return f


def content_part3():
    rows, defs = _bucket_rows()
    f = []
    f += [
        P("6. Source landscape and channel design", "h1"),
        P("TweetXFind searches seven keyless channels in parallel. Each channel implements the same contract: it "
          "accepts a query plan and a context, honours its circuit breaker before any network call, applies the "
          "window filter before emitting a result, and returns the number of results it emitted. A channel that "
          "fails returns zero and never stops the stream. The table lists the channels as registered in the code, "
          "taken from the live channel list recorded in the evidence folder."),
        evidence_text("channels-live.json", 1, 3, title="channels-live.json (excerpt, live server on port 8000)", width=118),
        grid([
            ["Channel name", "Label", "Source field", "Keyless", "Default on"],
            ["x", "X/Twitter", "X/Twitter", "Yes (requires_key null)", "Yes"],
            ["reddit", "Reddit", "Reddit", "Yes", "Yes"],
            ["threads", "Threads", "Threads", "Yes", "Yes"],
            ["ddg_news", "DuckDuckGo News", "News index", "Yes", "Yes"],
            ["bbc", "BBC", "BBC", "Yes", "Yes"],
            ["reuters", "Reuters", "Reuters", "Yes", "Yes"],
            ["aljazeera", "Al Jazeera", "Al Jazeera", "Yes", "Yes"],
        ], [W * 0.17, W * 0.22, W * 0.25, W * 0.2, W * 0.16]),
        Spacer(1, 4),
        P("6.1 Failure model", "h2"),
        P("Each channel is guarded by a breaker keyed by the channel and the query family. The breaker has three "
          "states. Closed means calls proceed. Open means calls are refused for a cooldown after repeated failures. "
          "Half open means one trial call is allowed after the cooldown. The breaker thresholds are set in config.py "
          "as BREAKER_MAX_ERRORS and BREAKER_MAX_CAPTCHA. The health panel reads the breaker snapshot, so an "
          "operator can see which channel has paused."),
        P("6.2 Why the search engine channels are kept", "h2"),
        P("The engine channels read public search engine indexes, which is the route the research found to be "
          "keyless. The Poudel and Weninger study shows that such indexes favour popular posts. The channels are kept "
          "because they are the only keyless route that returns anything, and the bias is declared. They are not "
          "presented as a complete or representative reading of the platform."),
        P("6.3 Engine notes from the earlier build", "h2"),
        P("The briefing recorded that one engine returned results for a site query on the first page only, that "
          "another indexed a different domain name than the one searched, and that several engines were circuit "
          "broken during testing. These are operational facts, and they are re-measured in the evaluation protocol "
          "rather than assumed."),
        Spacer(1, 4),
    ]

    f += [
        P("7. Algorithms", "h1"),
        P("This section states each algorithm in the form used by the code. Each one is followed by the source "
          "listing that implements it, read from the repository at build time, so the description and the code "
          "cannot drift apart without the build showing it."),
        P("7.1 Window model", "h2"),
        P("A window is a name with a number of hours, or no limit for any time. Requests are validated against the "
          "registry before any channel is contacted. The windows in this release are 24h (24 hours), 48h (48 hours), "
          "72h (72 hours), 7d (168 hours), 10d (240 hours), 30d (720 hours) and any."),
        code("tweetxfind/config.py", 66, 76, title="Window registry"),
        P("7.2 Age bucket assignment", "h2"),
        P("The age of a result is the difference between the current time and its publication time, both in India "
          "Standard Time. Buckets are half open intervals so that every age falls in exactly one bucket. A missing "
          "publication time goes to the undated bucket. A publication time after the current time goes to the future "
          "bucket. The rule is deterministic for a given clock, so the same result always lands in the same bucket "
          "within one search."),
        grid([["Bucket label", "Lower bound (hours)", "Upper bound (hours)"]] +
             [[d[0], d[1], d[2] if d[2] is not None else "none"] for d in defs],
             [W * 0.4, W * 0.3, W * 0.3]),
        Spacer(1, 4),
        code("tweetxfind/timeutil.py", 142, 175, title="Bucket table and assignment function"),
        P("7.3 Worked bucket examples computed at build time", "h2"),
        P("The table below was produced by calling the age function with a fixed set of ages, at the moment the report "
          "was built. It is a direct output of the code and not a hand written table."),
        grid(rows, [W * 0.5, W * 0.5]),
        Spacer(1, 4),
        P("7.4 Bucket counts in the completion event", "h2"),
        P("When a search finishes, the orchestrator sends one completion event. The event carries the total, the count "
          "per channel, the elapsed time, the breaker state, the number dropped as outside the window, the hydrated "
          "count, and the bucket counts. The bucket counts are computed in a single pass over the results emitted in "
          "the run."),
        code("tweetxfind/stream.py", 203, 226, title="Completion payload and bucket count helper"),
    ]
    return f


def content_part4():
    f = []
    f += [
        P("7.5 Watch mode and deduplication", "h2"),
        P("Watch mode is a browser timer. It repeats the most recent query every 2 minutes, but only when no stream "
          "is in flight and a query exists. Each incoming result is keyed by its canonical URL, falling back to its "
          "URL. A key already in the session set is ignored. The append operation is therefore idempotent: running "
          "the same query twice in a session does not duplicate any card, and a recheck adds only the new keys. "
          "The count of new items in the last check is shown beside the control."),
        code("frontend/src/App.tsx", 131, 145, title="Watch timer guarded by the stream flag"),
        code("frontend/src/App.tsx", 88, 100, title="Deduplication on arrival"),
        P("7.6 Proof obligations for the algorithms", "h2"),
        *bullets([
            "Buckets partition the age axis: every finite age falls in exactly one bucket (tested at boundaries in tests/test_buckets.py).",
            "Undated results never enter a dated bucket (tested).",
            "Future results never enter a past bucket (tested).",
            "Window validation rejects unknown names before any channel call (tested through request validation).",
            "Watch mode never starts a second stream while one is running (guarded by the streaming reference).",
            "The session list never contains two items with the same canonical key (guarded by the seen set).",
        ]),
        Spacer(1, 4),
    ]

    f += [
        P("8. Decision record", "h1"),
        P("Each decision below uses a fixed structure: context, options that were considered, the choice, the "
          "consequence, and the condition under which the decision should be reopened. Decisions are numbered so that "
          "later documents can refer to them."),
    ]
    decisions = [
        ("D1 Stay on keyless sources", "Context: the user declined the paid platform API when offered the choice. Options: paid API with a key, keyless only, scraping. Choice: keyless only. Consequence: partial coverage, no completeness claim. Reopen when: the user supplies a key and a budget."),
        ("D2 Do not scrape the platform", "Context: the terms prohibit scraping without consent and the crawler rules disallow general crawling. Choice: no channel targets the platform HTML. Consequence: coverage limited to indexes. Reopen when: written consent or a licence exists."),
        ("D3 Use IST for all times", "Context: the operator works in India Standard Time. Choice: all publication times are converted to IST before filtering or display. Consequence: the windows and buckets are IST based. Reopen when: multi zone display is required."),
        ("D4 Half open buckets", "Context: exact boundary values such as 24 hours must land in one bucket. Choice: intervals are [lower, upper). Consequence: a result exactly 24 hours old is in the 24 to 48 hour bucket. Reopen when: a reviewer asks for closed intervals."),
        ("D5 Undated is a bucket, not a guess", "Context: many feeds omit timestamps. Choice: undated results are counted separately. Consequence: totals stay honest and the undated count is visible. Reopen when: a reliable date extraction method is added."),
        ("D6 Future is a bucket", "Context: clock skew and bad source data can produce future timestamps. Choice: future results are counted separately. Consequence: anomalies are visible rather than hidden. Reopen when: sources are proven to use a fixed offset."),
        ("D7 Counts in the completion event", "Context: the page needs totals per bucket without recomputing from cards. Choice: the server computes counts once and sends them in the done event. Consequence: one source of truth. Reopen when: incremental counts are needed during the stream."),
        ("D8 Watch mode in the browser", "Context: a server side poller would run without a page and would add background traffic. Choice: the timer runs only while the page is open. Consequence: no traffic after the page closes. Reopen when: unattended monitoring is required."),
        ("D9 Recheck every 2 minutes", "Context: a faster loop adds load on sources that already rate limit. Choice: 120 seconds. Consequence: results lag by up to two minutes plus source delay. Reopen when: a source is shown to sustain a faster rate."),
        ("D10 Keep the search engine channels", "Context: they are the only keyless routes that return results, and their bias is known. Choice: keep them and declare the bias. Consequence: results skew toward popular posts. Reopen when: a less biased keyless route is found and tested."),
        ("D11 Report without hyphens in prose", "Context: an operator rule for the reports. Choice: the generator writes prose without hyphens. Consequence: consistent style; code and file names keep their hyphens. Reopen when: the rule is withdrawn."),
        ("D12 Keep the paid option documented, not built", "Context: the user declined the paid API for this phase. Choice: document the adapter design and cost model, do not implement. Consequence: the option is ready to build without new research. Reopen when: the user supplies a key and approves a budget."),
    ]
    f += [grid([["Decision", "Record"]] + [[a, b] for a, b in decisions], [W * 0.24, W * 0.76]), Spacer(1, 4)]

    f += [
        P("9. Evaluation methodology", "h1"),
        P("This section is the protocol for measuring retrieval quality. It is written before any measurement, so that "
          "the measurement cannot be shaped to fit a result. The protocol needs outbound access to the discovery "
          "sources and an operator machine. It was not run in this build, and no result from it is claimed."),
        P("9.1 Measures", "h2"),
        grid([
            ["Measure", "Definition", "Needs a reference"],
            ["Yield per channel", "Results emitted by a channel for one query and one window", "No"],
            ["Latency per channel", "Seconds from search start to the channel's last emitted result", "No"],
            ["Bucket distribution", "Share of results in each age bucket", "No"],
            ["Duplicate rate", "Share of emitted results that share a canonical key with an earlier result", "No"],
            ["Coverage ratio", "Results from the tool divided by results in a complete reference for the same query and window", "Yes, complete data"],
            ["Recall at depth k", "Share of the top k reference items that the tool returns", "Yes, complete data"],
            ["Rank agreement", "Kendall tau between the tool ranking and the reference ranking of top terms", "Yes, complete data"],
        ], [W * 0.24, W * 0.56, W * 0.20]),
        Spacer(1, 4),
        P("9.2 Protocol", "h2"),
        *bullets([
            "Fix the query list before running. Use at least five keywords chosen by the operator, recorded in advance.",
            "Run each query on each window (24h, 48h, 72h, 7d) at a fixed time of day, three times, at least two hours apart.",
            "Record the completion event for each run, including per channel counts and breaker states.",
            "Store the raw event stream as a file, not as a summary, so that any figure can be recomputed.",
            "Compute yield, latency, bucket distribution and duplicate rate with a script committed to the repository.",
            "Compute coverage and recall only where a complete reference exists for the same query and window.",
            "Report all runs, including the failed ones. A failed run is data, not an outlier to drop.",
        ]),
        P("9.3 Acceptance statements", "h2"),
        P("The evaluation supports only the following kinds of statement: the yield and latency that a channel showed in "
          "a named run; the bucket distribution in that run; the duplicate rate in that run; and, where a reference "
          "exists, the coverage ratio and recall in that run. It does not support a statement about the true share of "
          "posts on the platform, and it does not support a statement that covers future runs."),
        P("9.4 Regional selection method (future work)", "h2"),
        P("A regional filter would combine three signals: the language tag of the result where a source provides it, "
          "the top level domain of the result link, and place names in the text matched against a gazetteer. Each signal "
          "has a known error. The tag is missing for many items, the domain identifies the publisher and not the "
          "reader, and place names are ambiguous. The filter would therefore report which signal matched, and it would "
          "be evaluated with a labelled sample built by the operator before the filter is tuned."),
        Spacer(1, 4),
    ]
    return f


def content_part5():
    f = []
    f += [
        P("10. Method catalogue", "h1"),
        P("Fifteen methods were identified in the literature in section 5. Each entry states what the method measures, "
          "the work that introduced it, and what it needs. None was run in this build, because each needs a complete "
          "reference or live access to a source. The catalogue is the working plan for the evaluation in section 9."),
        grid([
            ["Method", "What it measures", "Introduced by", "Needs"],
            ["M1 Firehose comparison", "Coverage of a sample against the complete stream", "Morstatter et al. 2013", "Complete data"],
            ["M2 Daily coverage ratio", "Sample count divided by complete count for each day", "Morstatter et al. 2013", "Complete data"],
            ["M3 Kendall tau on top hashtags", "Agreement of ranked term lists", "Morstatter et al. 2013; Tromble et al. 2017", "Complete data"],
            ["M4 Logit on inclusion", "Which post features predict inclusion in a sample", "Tromble et al. 2017", "Complete data"],
            ["M5 Bootstrap bias window", "Time windows deviating by more than 3 sigma from a reference", "Morstatter et al. 2014", "Reference sample"],
            ["M6 OLS on daily counts", "Trend agreement between sample and complete data", "Pfeffer et al. 2019", "Complete data"],
            ["M7 Rate limit loss estimate", "Missing volume estimated from rate limit messages", "arXiv 2003.09557", "Rate limit messages"],
            ["M8 Random identifier sampling", "Probability sample from random account identifiers", "Cited in VBEST 2022", "Account identifiers"],
            ["M9 VBEST sampling", "Velocity based probability sampling through search", "VBEST 2022", "Search endpoint"],
            ["M10 Seed account collection", "All posts by chosen accounts and their interactions", "arXiv 2406.19867", "Account list"],
            ["M11 Keyword choice check", "Bias introduced by the chosen keywords", "arXiv 2406.19867", "Complete data"],
            ["M12 Search page comparison", "Bias of search engine results against complete data", "Poudel and Weninger 2024", "Complete data"],
            ["M13 Sample injection test", "Whether a sample can be steered by seeded posts", "Pfeffer et al. 2018", "Live platform access"],
            ["M14 Account over representation", "Accounts appearing more often than expected", "Pfeffer et al. 2018", "Sample data"],
            ["M15 Complete day baseline", "Recall against a complete 24 hour set", "Pfeffer et al. 2023", "Published dataset"],
        ], [W * 0.25, W * 0.35, W * 0.24, W * 0.16]),
        Spacer(1, 4),
        P("10.1 Why no catalogue method can estimate recall with keyless sources alone", "h2"),
        P("Each method compares a sample with a reference, or needs live platform access. The keyless channels cannot "
          "provide a complete reference, and they cannot provide live platform access. Recall of the tool therefore "
          "cannot be estimated from keyless data alone. Any figure for recall must come from a run that includes a "
          "complete reference, which is the paid route in section 12."),
        Spacer(1, 4),
    ]

    f += [
        P("11. Threats to validity", "h1"),
        P("A method is only as trustworthy as the threats it has addressed. The threats below are listed with the "
          "mitigation in place and the residual risk."),
        grid([
            ["Threat", "Mechanism", "Mitigation in place", "Residual risk"],
            ["Index bias", "Search indexes favour popular posts", "Declared on screen and in the report", "High for any popularity sensitive question"],
            ["Source outage", "A channel fails or is blocked", "Breaker, zero return on failure, visible state", "Silent gaps if a source fails quietly"],
            ["Timestamp error", "Sources give wrong or missing times", "Undated and future buckets", "Wrong times inside a dated bucket"],
            ["Duplicate inflation", "The same post arrives from two channels", "Canonical URL deduplication", "Different URLs for one post"],
            ["Clock drift", "Local clock differs from IST", "Times computed against the local IST clock", "Errors equal to clock drift"],
            ["Selection by operator", "Keyword choice shapes results", "Keyword choice declared as the operator's responsibility", "Keyword bias not corrected"],
            ["Stale cache", "Cached results reused after the window moved", "Cache holds results for 20 minutes and is keyed by query and window", "Up to 20 minutes of staleness"],
            ["Measurement not run", "No live numbers from this build", "Protocol in section 9, evidence limited to the POC", "No empirical recall or yield claim"],
        ], [W * 0.17, W * 0.27, W * 0.30, W * 0.26]),
        Spacer(1, 4),
    ]

    f += [
        P("12. Cost model for the paid option", "h1"),
        P("The paid option is the only route in the research to near complete keyword data. It is documented here as "
          "a decision for the operator, and it is not built. The price figures come from 2026 secondary summaries of the "
          "platform pricing, and they must be checked against the official price list before any budget is set."),
        grid([
            ["Posts read in a month", "Cost at the reported read price", "Share of the monthly read cap"],
            ["10,000", "about $50", "0.3 percent"],
            ["100,000", "about $500", "3.3 percent"],
            ["1,000,000", "about $5,000", "33.3 percent"],
            ["3,000,000", "about $15,000", "100 percent (cap for self serve accounts)"],
        ], [W * 0.32, W * 0.34, W * 0.34]),
        Spacer(1, 4),
        P("12.1 Design of the paid adapter", "h2"),
        *bullets([
            "The key is read from an environment variable and never written to the repository or to logs.",
            "The adapter follows the pagination token until it is absent, including pages that are empty but carry a token.",
            "A spend cap set in configuration stops the run before the cap is exceeded, and the running cost is shown on screen.",
            "Every request and response count is recorded in the search log so that the cost of a run can be reconciled.",
            "The adapter is added as a channel that declares a key requirement, so the registry audit must be changed deliberately.",
        ]),
        Spacer(1, 4),
    ]

    f += [
        P("13. Policy, privacy and security", "h1"),
        P("TweetXFind stores what it needs for the search and nothing else. Searches and results are logged locally for "
          "the operator, and results are cached in memory for 20 minutes. The product has no user accounts and sends "
          "no analytics. The interface footer states the policy in plain words: zero API keys, zero logins, zero CAPTCHA "
          "bypass, no VPN, Tor or Docker."),
        grid([
            ["Area", "Control", "Evidence"],
            ["Credentials", "No key is read, stored or required by any channel", "Registry audit; zero API audit test"],
            ["Forbidden routes", "No CAPTCHA solving, proxy rotation or login automation", "Zero API audit test scans the code tree"],
            ["Logs", "Searches and results are stored locally for the operator", "Store module; health panel shows counts"],
            ["Outbound traffic", "Only to the configured discovery sources", "Channel list in the health report"],
            ["Front end input", "Search text is passed as a parameter, not as markup", "Typed API request model"],
        ], [W * 0.2, W * 0.45, W * 0.35]),
        Spacer(1, 4),
    ]
    return f


def content_part6():
    f = []
    f += [
        P("14. Reproducibility procedure", "h1"),
        P("Every statement in this document can be checked with the steps below. The commands are written for Windows "
          "Command Prompt. Each step names the file it produces."),
        *bullets([
            "Install: create a virtual environment, activate it with call .venv\\Scripts\\activate.bat, and run pip install -e \".[dev]\".",
            "Test: run python -m pytest tests -p no:warnings. The expected result is 170 passed.",
            "Build the front end: change into the frontend folder, run npm install and npm run build. The build runs the type checker first.",
            "Run the server: python -m tweetxfind.cli serve --port 8000, then open http://127.0.0.1:8000/.",
            "Check the health report: open http://127.0.0.1:8000/api/health in the browser.",
            "Run the proof of concept: see the POC document, section 12.",
        ]),
        Spacer(1, 4),
        P("14.1 Evidence files", "h2"),
        grid([
            ["File in docs/report/evidence", "What it records"],
            ["pytest-summary.txt", "Full test run with the total"],
            ["pytest-collected.txt", "Per file test counts"],
            ["frontend-build.txt", "Type check and production build output"],
            ["health-live-8000.json", "Health report from the live server"],
            ["channels-live.json", "Channel registry from the live server"],
            ["fixture-sse-stream.txt", "Raw server sent event stream from the fixture run"],
            ["health-fixture.json", "Health report from the fixture server"],
            ["egress-check.txt", "Direct reachability test from the build environment"],
        ], [W * 0.4, W * 0.6]),
        Spacer(1, 4),
    ]

    f += [
        P("15. References", "h1"),
        P("The references are listed in the order they are cited in this document. Summaries are based on abstracts and "
          "search excerpts, as stated in section 5."),
        *bullets([
            "Tromble, R., Storz, A. and Stockmann, D. (2017). We Don't Know What We Don't Know: When and How the Use of Twitter's Public APIs Biases Scientific Inference. SSRN 3079927.",
            "Morstatter, F., Pfeffer, J., Liu, H. and Carley, K. M. (2013). Is the Sample Good Enough? Comparing Data from Twitter's Streaming API with Twitter's Firehose. ICWSM 2013. arXiv 1306.5204.",
            "Morstatter, F., Pfeffer, J. and Liu, H. (2014). When is it Biased? Assessing the Representativeness of Twitter's Streaming API. WWW 2014 Companion.",
            "Pfeffer, J., Mayer, K. and Morstatter, F. (2018). Tampering with Twitter's Sample API. EPJ Data Science 7:50.",
            "Poudel, A. and Weninger, T. (2024). Navigating the Post-API Dilemma: Search Engine Results Pages Present a Biased View of Social Media Data. WWW 2024. arXiv 2401.15479.",
            "Pfeffer, J., Mooseder, A., Lasser, J., Hammer, L., Stritzel, O. and Garcia, D. (2023). This Sample Seems to Be Good Enough! Assessing Coverage and Temporal Reliability of Twitter's Academic API. ICWSM 2023 17(1).",
            "Pfeffer, J., Matter, D., Jaidka, K. and others (2023). Just Another Day on Twitter: A Complete 24 Hours of Twitter Data. ICWSM 2023. arXiv 2301.11429.",
            "Bruns, A. and Weller, K. (2014). Twitter data analytics: or the pleasures and perils of studying Twitter. Aslib Journal of Information Management 66(3).",
            "Sweet tweets: evaluating a new approach for probability based sampling of Twitter (VBEST). EPJ Data Science 11:9 (2022).",
            "Variation across Scales: Measurement Fidelity under Twitter Data Sampling. arXiv 2003.09557 (2020).",
            "Sampled datasets risk substantial bias in the identification of political polarization on social media. arXiv 2406.19867 (2024).",
        ]),
        Spacer(1, 4),
    ]

    f += [
        P("Appendix A. Source listings used by this document", "h1"),
        P("The listings below are the exact source lines the document describes. They are read from the repository when "
          "the report is built."),
        code("tweetxfind/timeutil.py", 1, 60, title="Time utilities (part one)"),
        code("tweetxfind/timeutil.py", 61, 120, title="Time utilities (part two)"),
        code("tweetxfind/timeutil.py", 121, 175, title="Time utilities (part three)"),
        code("tests/test_buckets.py", 1, 56, title="Bucket tests"),
        code("tweetxfind/stream.py", 196, 226, title="Completion payload"),
    ]
    return f


def content_appendix_b():
    return [
        P("Appendix B. Full source listings of the configuration and state machines", "h1"),
        P("Each listing shows the file as it stands in the repository at build time. Lines longer than 118 characters are "
          "cut in this document only; the repository file is complete.", "small"),
        code("tweetxfind/config.py", 1, 154, title="Configuration"),
        code("tweetxfind/models.py", 1, 101, title="Request and result models"),
        code("tweetxfind/circuit.py", 1, 155, title="Circuit breaker"),
        code("tweetxfind/channels/base.py", 1, 51, title="Channel contract"),
        code("tests/test_zero_api_audit.py", 1, 106, title="Zero key policy audit test"),
    ]
