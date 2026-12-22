#!/usr/bin/env python3
"""Render docs/FACEBOOK_RUNBOOK.md to docs/report/ENGN-F1-Facebook-Runbook.pdf (same house style)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from reportlab.platypus import PageBreak, Preformatted, Spacer
from reportlab.lib.styles import ParagraphStyle

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import build_reports as br  # noqa: E402
import report_kit as kit  # noqa: E402

SRC = kit.ROOT / "docs" / "FACEBOOK_RUNBOOK.md"
CODE = ParagraphStyle("rb_code", fontName="Courier", fontSize=7.4, leading=9.6, textColor=kit.GOLD_HI,
                      backColor=None, leftIndent=6)


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _inline(s: str) -> str:
    s = _esc(s)
    s = re.sub(r"`([^`]+)`", r"<font face='Courier'>\1</font>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    return s


def convert(md: str):
    out = []
    lines = md.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            block = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                block.append(lines[i])
                i += 1
            out.append(Preformatted("\n".join(block), CODE))
            out.append(Spacer(1, 5))
        elif line.startswith("# "):
            out.append(kit.P(_inline(line[2:]), "title"))
        elif line.startswith("## "):
            out.append(kit.P(_inline(line[3:]), "h1"))
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(set(c) <= set("-: ") for c in cells):
                    rows.append(cells)
                i += 1
            if rows:
                n = len(rows[0])
                widths = [kit.W / n] * n
                out.append(kit.grid([[_inline(c) for c in r] for r in rows], widths))
                out.append(Spacer(1, 6))
            continue
        elif line.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                items.append(_inline(lines[i][2:]))
                i += 1
            out.extend(kit.bullets(items))
            continue
        elif line.strip():
            out.append(kit.P(_inline(line)))
        i += 1
    return out


def cover():
    return [Spacer(1, 22 * kit.mm),
            kit.P("ENGN-F1 Facebook Runbook", "title"),
            kit.P("How to run the Facebook Page channel once Meta approves the app, what each status means, "
                  "and the rules for running it.", "subtitle"),
            Spacer(1, 6 * kit.mm),
            kit.glass([kit.P("Status: the channel is tested but is not in the product search. "
                             "Live results need Meta approval and a token on your machine. "
                             "This sandbox cannot reach Facebook, so no live result is shown here.", "body")]),
            PageBreak()]


if __name__ == "__main__":
    body = convert(SRC.read_text(encoding="utf-8"))
    br.build("ENGN-F1-Facebook-Runbook.pdf", "ENGN-F1 Facebook Runbook", cover(), body)
