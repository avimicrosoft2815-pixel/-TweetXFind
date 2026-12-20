"""Content of the TweetXFind proof of concept (POC) report. Prose uses no hyphens by house rule."""

from __future__ import annotations

from reportlab.lib.units import mm
from reportlab.platypus import Spacer

from report_kit import (
    P, W, SHOTS, bullets, code, glass, grid, shot, evidence_text,
)


def content():
    f = []
    f += [
        P("1. Objective of the proof of concept", "h1"),
        P("The proof of concept (POC) shows that the TweetXFind pipeline works from the search box to the age chips, "
          "and it records what was run, what it produced, and what it could not show. It was built to answer four "
          "questions. Does the server accept a window, run channels, and emit a completion event with bucket counts. "
          "Does the browser show one chip per non empty bucket and the right number of cards. Does the health report "
          "describe the registry and the breakers. Do the tests and the production build pass on the code that was "
          "merged."),
        glass([
            P("<b>What the POC supports</b>", "h3"),
            *bullets([
                "The window registry, the bucket function, the completion payload and the request validation behave as "
                "the test suite states (170 tests passed).",
                "The browser shows seven cards and the six expected chips for a fixture run with known ages.",
                "The production front end builds and type checks.",
                "The health report lists seven zero key channels with requires_key null.",
            ]),
            P("<b>What the POC does not support</b>", "h3"),
            *bullets([
                "Any claim about live results from the discovery sources. The build environment could not reach them.",
                "Any claim about coverage, recall, yield or latency on the platform.",
                "Any claim that the tool returns every post on a keyword, or returns results in real time.",
            ]),
        ]),
        Spacer(1, 4),
    ]

    f += [
        P("2. Environment", "h1"),
        P("The POC ran in a Linux build sandbox. The operator's Windows machine was used separately for an install "
          "check, described in section 9. The table records the tools used in the sandbox. The full environment record "
          "is in the evidence folder."),
        grid([
            ["Item", "Value", "Source"],
            ["Operating system", "Linux sandbox", "Build environment"],
            ["Python", "3.11.2 in the sandbox; 3.14 wheels on the operator's Windows machine", "environment.txt and the operator install log"],
            ["Node", "v22.22.3, npm 10.9.8", "environment.txt"],
            ["Product version", "1.0.0 (health report)", "health-live-8000.json"],
            ["Repository head", "66211d7 before this report, merged mains through e64a0cc", "git log"],
            ["Browser for checks", "Chromium driven by Playwright in the sandbox", "scripts/poc/check_chips.py"],
        ], [W * 0.2, W * 0.45, W * 0.35]),
        Spacer(1, 4),
        evidence_text("environment.txt", 1, 24, title="environment.txt (excerpt)"),
    ]

    f += [
        P("3. Architecture walkthrough", "h1"),
        P("The product has three layers. The browser layer is a React and TypeScript single page application. The "
          "server layer is a FastAPI application that streams results over server sent events. The discovery layer is a "
          "set of channels behind one contract. The table lists the components and the file that implements each one."),
        grid([
            ["Layer", "Component", "File"],
            ["Browser", "Search bar, window selector, channel toggles, watch control, stats bar, result cards", "frontend/src/App.tsx and frontend/src/components"],
            ["Browser", "Typed API client for search, channels and health", "frontend/src/api.ts"],
            ["Server", "Request model with window validation", "tweetxfind/models.py"],
            ["Server", "Search orchestrator: parallel channels, arrival order, completion payload", "tweetxfind/stream.py"],
            ["Server", "HTTP routes: stream, json search, channels, health, stats", "tweetxfind/server.py"],
            ["Discovery", "Channel contract and registry", "tweetxfind/channels/base.py and __init__.py"],
            ["Discovery", "News channels and the engine channels", "tweetxfind/channels/news.py and openweb.py"],
            ["Support", "Time handling in IST, age buckets", "tweetxfind/timeutil.py"],
            ["Support", "Breakers, health report, store", "tweetxfind/circuit.py, health.py, store.py"],
        ], [W * 0.14, W * 0.5, W * 0.36]),
        Spacer(1, 4),
        P("3.1 Request flow", "h2"),
        *bullets([
            "The browser sends the query, the window, the depth and the enabled channels to the stream route.",
            "The server validates the request. An unknown window is rejected before any channel is called.",
            "Each enabled channel runs in parallel. A channel honours its breaker, applies the window, and emits results.",
            "The orchestrator sends each result as a server sent event as soon as it arrives.",
            "When every channel has finished, the orchestrator sends one completion event with totals and bucket counts.",
            "The browser appends results by canonical URL and shows the bucket chips from the completion event.",
        ]),
        Spacer(1, 4),
    ]

    f += [
        P("4. Build and test evidence", "h1"),
        P("4.1 Test run", "h2"),
        P("The full test suite was run on the merged code. The summary line below is copied from the run."),
        evidence_text("pytest-summary.txt", 1, 4, title="pytest-summary.txt (excerpt)"),
        P("4.2 Tests per file", "h2"),
        P("The per file counts were collected without running the tests. They show how the 170 passing tests are "
          "distributed across the areas of the product."),
        evidence_text("pytest-collected.txt", 1, 22, title="pytest-collected.txt"),
        P("4.3 Bucket tests", "h2"),
        P("The bucket tests cover the boundaries, the undated and future paths, the window registration, the request "
          "acceptance, and the 48 hour membership. The file is listed in appendix A."),
        P("4.4 Front end build", "h2"),
        P("The front end runs the TypeScript checker before the production build. The output below is the build step of "
          "the run recorded in the evidence folder."),
        evidence_text("frontend-build.txt", 1, 12, title="frontend-build.txt"),
        P("4.5 Audit status", "h2"),
        P("The dependency audit of the front end reports two advisories on the installed Vite version, one moderate and "
          "one critical. The fix is a major version change. A manual upgrade to Vite 6 was tested in the sandbox and the "
          "build passed with zero advisories, but the change was reverted at the operator's request, so the merged "
          "product still carries the two advisories. The change is recorded in section 11."),
        Spacer(1, 4),
    ]
    return f


def content2():
    f = []
    f += [
        P("5. Runtime evidence", "h1"),
        P("5.1 Health report from the fixture run", "h2"),
        P("The health report confirms the registry audit and the zero key policy for the channels registered in the "
          "fixture run. The excerpt is copied from the evidence file."),
        evidence_text("health-fixture.json", 1, 1, title="health-fixture.json (first line, truncated at 118 characters)", width=118),
        P("5.2 Health report from the live server", "h2"),
        P("The live server on port 8000 was started from the same code. Its health report lists the seven live channels "
          "with requires_key null. The status is ok, which means the registry audit, the zero key check, the breakers and "
          "the store checks all passed at the time of the call."),
        evidence_text("health-live-8000.json", 1, 1, title="health-live-8000.json (first line, truncated)", width=118),
        P("5.3 Stream evidence from the fixture run", "h2"),
        P("The stream below is the raw server sent event output for the query fixture with the 7 day window. It shows the "
          "status events, one event per result, and the completion event with the bucket counts. The excerpt contains "
          "the completion event, which is the event the browser uses for the chips."),
        evidence_text("fixture-sse-stream.txt", 24, 30, title="fixture-sse-stream.txt (completion excerpt)"),
        Spacer(1, 4),
    ]

    f += [
        P("6. End to end fixture run", "h1"),
        P("The build sandbox cannot reach the live discovery sources, so the end to end check uses a fixture channel. The "
          "fixture channel emits seven results with known ages, which makes the expected bucket counts known before the "
          "run. The fixture launcher replaces the live channels with that one channel and then serves the real application. "
          "Nothing else in the pipeline is replaced."),
        code("scripts/poc/fixture_server.py", 25, 34, title="Fixture ages"),
        code("scripts/poc/fixture_server.py", 36, 63, title="Fixture channel"),
        P("6.1 Browser check", "h2"),
        P("The browser check selects the 7 Days window, enters the fixture keyword, waits for cards, reads each bucket chip, "
          "and compares the result with the expected values. The check prints a JSON object and a single PASS or FAIL line."),
        evidence_text("chips-check.txt", 1, 20, title="chips-check.txt, output of scripts/poc/check_chips.py"),
        shot("06-age-chips-fixture.png", "Figure 6. The fixture run in the browser. Seven cards and six chips for the "
             "expected buckets. The header badge is the health check, and it reads ok when the report loads."),
        Spacer(1, 4),
    ]
    return f


def content3():
    f = []
    f += [
        P("7. Interface gallery", "h1"),
        P("The figures below were captured from the running application. Two captions carry a qualification that must be "
          "read with the figure."),
        shot("01-landing-desktop.png", "Figure 1. The landing page on a desktop screen."),
        shot("02-health-panel.png", "Figure 2. The health panel with the state of each channel."),
        shot("03-live-search-no-egress.png", "Figure 3. A live search in an environment with no outside access. This capture "
             "predates the current wording of the empty state, so the text on screen can differ from the current build."),
        shot("04-results-SYNTHETIC-DATA.png", "Figure 4. Result cards with synthetic sample data written for the demonstration. "
             "The results are not real posts."),
        shot("05-landing-mobile.png", "Figure 5. The landing page on a narrow screen."),
        Spacer(1, 4),
    ]

    f += [
        P("8. Live source attempt and what it shows", "h1"),
        P("The live channels were not exercised in the build sandbox, because the sandbox could reach only the package "
          "registries and the code host. The direct connection test is recorded in the evidence folder."),
        evidence_text("egress-check.txt", 1, 14, title="egress-check.txt"),
        P("8.1 What this result means", "h2"),
        P("The result shows the environment limit. It does not show that the live sources are down. The operator's "
          "machine has outbound access, and the live run of section 9 of the methodology must be carried out there."),
        P("8.2 The header badge reading DOWN", "h2"),
        P("An operator reported that the header badge read DOWN while a search for a keyword returned no results. The "
          "badge reads its state from the health report. The badge showed a failure label when the health request did not "
          "return a successful response, and the label gave no reason. The request path was checked. The same endpoint "
          "returned status ok in the sandbox, so the failure could not be reproduced here. The change made in response "
          "shows the failure reason on hover and in the popup, and the label now reads unreachable instead of DOWN. The "
          "operator was asked to open the health address in the browser to see the raw response. That response decides "
          "whether the cause is the browser, the address used, or the server."),
        code("frontend/src/components/HealthPanel.tsx", 28, 42, title="Health badge after the change"),
        Spacer(1, 4),
    ]

    f += [
        P("9. Operator install evidence", "h1"),
        P("The operator ran the install block on a Windows 10 machine in Command Prompt. The output shows the following "
          "steps completed: the virtual environment was created and activated; pip installed the package in editable mode "
          "with its development extras; npm installed the front end packages with 2 advisories reported, one moderate and "
          "one critical; the type checker and the production build passed; and the server started on 0.0.0.0 port 8000. "
          "The server printed one expected warning from a source that returned an unauthorised response, and it continued."),
        grid([
            ["Step", "Result on the operator's machine"],
            ["Virtual environment", "Created and activated with call .venv\\Scripts\\activate.bat"],
            ["Python package", "tweetxfind 1.0.0 installed in editable mode with dev extras"],
            ["Front end packages", "68 packages added; 2 advisories reported (1 moderate, 1 critical)"],
            ["Front end build", "Type check and vite build passed; 155.82 kB bundle at that time"],
            ["Server", "Started on 0.0.0.0:8000; application startup complete"],
            ["Source warning", "A source returned HTTP 401; the app re-warmed and continued"],
            ["Folder used", "A folder without a git clone; git pull failed there; the fix is a fresh clone"],
        ], [W * 0.26, W * 0.74]),
        Spacer(1, 4),
    ]
    return f


def content4():
    f = []
    f += [
        P("10. Code evidence for the POC", "h1"),
        P("The listings below are the exact lines that the POC relies on. They are read from the repository at build time."),
        code("tweetxfind/timeutil.py", 142, 175, title="Age bucket table and function"),
        code("tweetxfind/stream.py", 203, 226, title="Completion payload and bucket counts"),
        code("frontend/src/App.tsx", 131, 145, title="Watch timer"),
        code("frontend/src/components/StatsBar.tsx", 1, 14, title="Chip ordering and props"),
        code("frontend/src/components/StatsBar.tsx", 36, 46, title="Chip rendering"),
        P("11. Known issues and open items", "h1"),
        grid([
            ["Item", "State", "Why it is open"],
            ["Header badge DOWN", "Changed to unreachable with the reason on hover; cause not reproduced", "Needs the raw health response from the operator's browser"],
            ["Live source results", "Not measured", "No outbound access from the build sandbox"],
            ["Age chips with live data", "Verified with the fixture only", "Live sources were not reachable"],
            ["Front end advisories", "2 reported on the installed Vite version", "The fix is a major version change; a tested upgrade was reverted at the operator's request"],
            ["Video subtitle wording", "The earlier demonstration subtitle describes storage inaccurately", "Needs a re-render of the demonstration video"],
            ["Regional filter", "Not built", "Method defined in the methodology, section 9.4"],
            ["Paid adapter", "Not built", "Waiting for the operator's key and approved spend cap"],
            ["Windows source warning", "A source returned HTTP 401 on the operator's machine", "Expected behaviour; the source pauses and retries"],
        ], [W * 0.24, W * 0.38, W * 0.38]),
        Spacer(1, 4),
        P("12. Reproduce the proof of concept on Windows", "h1"),
        P("The steps below use Windows Command Prompt. Run them in the repository folder after the install block."),
        *bullets([
            "Start the fixture server in one window: python scripts\\poc\\fixture_server.py --port 8011",
            "In a second window, run the browser check: python scripts\\poc\\check_chips.py. The check needs Playwright and a Chromium binary, and CHROME_PATH must point to it.",
            "Open http://127.0.0.1:8011/ and run a search for fixture with the 7 Days window to see the chips.",
            "Run the tests: python -m pytest tests -p no:warnings. The expected result is 170 passed.",
        ]),
        Spacer(1, 4),
        P("Appendix B. Fixture launcher and browser check listings", "h1"),
        code("scripts/poc/fixture_server.py", 1, 15, title="Fixture launcher header"),
        code("scripts/poc/fixture_server.py", 65, 78, title="Fixture launcher entry point"),
        code("scripts/poc/check_chips.py", 1, 56, title="Browser check"),
    ]
    return f


CUT_NOTE = ("Each listing shows the file as it stands in the repository at build time. Lines longer than 118 "
            "characters are cut in this document only; the repository file is complete.")


def content5():
    f = [
        P("Appendix C. Full source listings of the code the POC exercises", "h1"),
        P(CUT_NOTE, "small"),
        code("tweetxfind/server.py", 1, 202, title="HTTP server and routes"),
        code("tweetxfind/stream.py", 1, 273, title="Search orchestrator"),
        code("frontend/src/App.tsx", 1, 260, title="Application component"),
        code("tests/test_api.py", 1, 129, title="API tests"),
        code("tests/test_stream.py", 1, 194, title="Stream tests"),
    ]
    return f
