#!/usr/bin/env python3
"""Zero-API / zero-login / zero-bypass source audit (policy gate).

Scans product source for forbidden patterns and exits non-zero on any hit.
This is the automated enforcement of ULTRA_PROMPT.md §0.

Usage: python scripts/audit_zero_api.py [--root DIR]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# Patterns are assembled from fragments so this script does not trip the
# gate on itself. Keep in sync with tweetxfind/config.py FORBIDDEN_PATTERNS.
FORBIDDEN_PATTERNS: tuple[str, ...] = (
    "API" + "_KEY",
    "media" + "cloud",
    "ser" + "per",
    "sear" + "xng",
    "pull" + "push",
    "tw" + "scrape",
    "nit" + "ter",
    "xc" + "ancel",
    "auth" + "_token",
    "guest" + "-token",
    "oauth" + "_token",
)

AUDIT_ALLOWLIST: tuple[str, ...] = (
    "ULTRA_PROMPT.md",
    "scripts/audit_zero_api.py",
    "tests/test_zero_api_audit.py",
    "tests/conftest.py",
)

AUDIT_EXCLUDE_DIRS: tuple[str, ...] = (
    "node_modules",
    "dist",
    ".git",
    "__pycache__",
    ".venv",
    "venv",
    ".mypy_cache",
    ".pytest_cache",
)

SCAN_DIRS: tuple[str, ...] = ("tweetxfind", "frontend/src", "scripts", "docs")
SCAN_FILES: tuple[str, ...] = ("README.md", "pyproject.toml", "Makefile", ".env.example")
SCAN_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".md", ".css", ".html", ".json", ".yml", ".yaml"}


def _is_excluded(rel: str) -> bool:
    parts = rel.split("/")
    return any(ex in parts or rel.startswith(ex) for ex in AUDIT_EXCLUDE_DIRS)


def _allowed(rel: str) -> bool:
    return any(rel == a or rel.endswith("/" + a) for a in AUDIT_ALLOWLIST)


def iter_source_files(root: Path):
    for d in SCAN_DIRS:
        base = root / d
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if not p.is_file() or p.suffix.lower() not in SCAN_SUFFIXES:
                continue
            rel = str(p.relative_to(root))
            if _is_excluded(rel):
                continue
            yield rel, p
    for f in SCAN_FILES:
        p = root / f
        if p.is_file():
            yield f, p


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = ap.parse_args()
    root = Path(args.root)

    compiled = [(pat, re.compile(re.escape(pat), re.IGNORECASE)) for pat in FORBIDDEN_PATTERNS]
    hits: list[str] = []
    scanned = 0

    for rel, path in iter_source_files(root):
        if _allowed(rel):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        scanned += 1
        for pat, rx in compiled:
            for i, line in enumerate(text.splitlines(), 1):
                if rx.search(line):
                    hits.append(f"{pat!r}  {rel}:{i}: {line.strip()[:100]}")

    if hits:
        print("ZERO-API AUDIT FAILED — forbidden pattern hits:")
        for h in hits[:40]:
            print(f"  {h}")
        print(f"\n{len(hits)} hit(s) across {scanned} scanned file(s).")
        return 1

    print(f"ZERO-API AUDIT PASSED — {scanned} file(s) scanned, 0 hits.")
    print(f"patterns enforced ({len(FORBIDDEN_PATTERNS)}): " + ", ".join(FORBIDDEN_PATTERNS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
