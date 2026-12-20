#!/usr/bin/env python3
"""Build the two TweetXFind PDFs: the Methodology report and the Proof of concept report.

Outputs:
  docs/report/TweetXFind-Methodology.pdf
  docs/report/TweetXFind-POC.pdf
Requires reportlab. Images come from docs/report/screenshots, evidence text from docs/report/evidence,
and code listings are read from the repository at build time.
"""

from __future__ import annotations

import sys
from pathlib import Path

from reportlab.platypus import PageBreak, SimpleDocTemplate

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import report_kit as kit  # noqa: E402
import report_methodology as meth  # noqa: E402
import report_poc as poc  # noqa: E402

OUT_DIR = kit.ROOT / "docs" / "report"


def cover(title, subtitle, lines):
    from reportlab.platypus import Spacer

    return [
        Spacer(1, 26 * kit.mm),
        kit.P(title, "title"),
        kit.P(subtitle, "subtitle"),
        Spacer(1, 6 * kit.mm),
        kit.glass([kit.P(l, "body") for l in lines]),
        Spacer(1, 8 * kit.mm),
    ]


def flatten(items):
    out = []
    for it in items:
        if isinstance(it, (list, tuple)):
            out.extend(flatten(it))
        else:
            out.append(it)
    return out


def build(out_name, footer, cover_flow, body):
    kit.FOOTER["label"] = footer
    out = OUT_DIR / out_name
    doc = SimpleDocTemplate(
        str(out), pagesize=kit.A4, leftMargin=kit.MARGIN, rightMargin=kit.MARGIN,
        topMargin=18 * kit.mm, bottomMargin=20 * kit.mm, title=footer, author="TweetXFind",
    )
    story = flatten(cover_flow + body)
    doc.build(story, onFirstPage=kit.on_page, onLaterPages=kit.on_page)
    print("wrote", out)
    return out


def main() -> None:
    meth_cover = cover(
        "TweetXFind",
        "Methodology: research, design, algorithms, evaluation and limits",
        [
            "This document explains how TweetXFind was designed, why each decision was taken, how each algorithm works, "
            "and how each claim can be checked against the repository.",
            "Scope line: TweetXFind uses only public, keyless sources. It does not provide complete keyword coverage, "
            "it does not provide live retrieval of every post, and it does not use the official platform API.",
            "Companion document: TweetXFind-POC.pdf records the proof of concept and its evidence.",
        ],
    )
    build(
        "TweetXFind-Methodology.pdf",
        "TweetXFind  |  Methodology",
        meth_cover,
        meth.content() + meth.content_part2() + meth.content_part3() + meth.content_part4()
        + meth.content_part5() + meth.content_part6() + meth.content_appendix_b(),
    )

    poc_cover = cover(
        "TweetXFind",
        "Proof of concept: what was built, what was run, and what the evidence shows",
        [
            "This document records the proof of concept end to end, from the search box to the age chips, and the "
            "evidence files that back each statement.",
            "It also states what the proof of concept cannot show, including live results from the discovery sources, "
            "which the build environment could not reach.",
            "Companion document: TweetXFind-Methodology.pdf explains the method and the decisions.",
        ],
    )
    build(
        "TweetXFind-POC.pdf",
        "TweetXFind  |  Proof of concept",
        poc_cover,
        poc.content() + poc.content2() + poc.content3() + poc.content4() + poc.content5(),
    )


if __name__ == "__main__":
    main()
