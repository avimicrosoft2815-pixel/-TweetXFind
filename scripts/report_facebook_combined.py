#!/usr/bin/env python3
"""Build one combined ENGN-F1 Facebook PDF: research and plan, in one document.

Output: docs/report/ENGN-F1-Facebook-Research-and-Plan.pdf
Status: research and proposal only. Implementation is on hold, as the project owner asked.
"""

from __future__ import annotations

import sys
from pathlib import Path

from reportlab.platypus import PageBreak, Spacer

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import build_reports as br  # noqa: E402
import report_facebook as fb  # noqa: E402
import report_kit as kit  # noqa: E402

P = kit.P
mm = kit.mm


def cover():
    return [
        Spacer(1, 22 * mm),
        P("ENGN-F1 Facebook", "title"),
        P("Research and plan: what Facebook allows, what it does not, and the proposed Page scoped channel", "subtitle"),
        Spacer(1, 6 * mm),
        kit.glass([
            P("Date: 21 December 2026. Part 1 is the research. Part 2 is the plan, which is a proposal.", "body"),
            P("Status: research complete. Implementation is on hold, as the project owner asked. "
              "This document does not claim that any Facebook code exists.", "body"),
            P("Rules: zero API keys, zero login, zero cookies, zero CAPTCHA or proof of work bypass, no Tor, no VPN, no Docker.", "body"),
            P("Evidence: public Meta documentation read in December 2026, and the three uploaded reports. "
              "The build sandbox cannot reach Facebook, so no Facebook call was made.", "body"),
        ]),
        Spacer(1, 6 * mm),
        P("Executive summary", "h1"),
        P("Facebook has no public keyword search that a zero key, zero login app can use. The only official route to public "
          "Page content is Page Public Content Access. It needs App Review and Business Verification, and Meta limits it to "
          "analyzing or displaying Page posts and engagement. Scraping, session reuse, and bypass methods are excluded by the "
          "rules. The plan is a Page scoped channel that starts only after the project owner decides to begin the Meta "
          "approval process."),
    ]


def body():
    part1 = [PageBreak(), P("Part 1. Research", "h1")] + fb.research_body()
    part2 = [PageBreak(), P("Part 2. Plan (proposal, not implemented)", "h1")] + fb.proposal_body()
    return part1 + part2


if __name__ == "__main__":
    br.build("ENGN-F1-Facebook-Research-and-Plan.pdf", "ENGN-F1 Facebook: Research and Plan",
             cover(), body())
