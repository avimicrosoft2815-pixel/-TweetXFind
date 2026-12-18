"""THE POLICY GATE — zero-API / zero-login / zero-bypass source audit.

Scans the entire source tree for forbidden patterns. Any hit outside the
allowlist fails the build. This is the automated enforcement of
ULTRA_PROMPT.md §0 — keep the pattern list in sync with config.FORBIDDEN_PATTERNS.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tweetxfind.config import AUDIT_ALLOWLIST, AUDIT_EXCLUDE_DIRS, FORBIDDEN_PATTERNS

ROOT = Path(__file__).resolve().parent.parent

#: Scan targets: all product source (backend + frontend + docs that ship).
SCAN_DIRS = ("tweetxfind", "frontend/src", "scripts", "docs")
SCAN_FILES = ("README.md", "pyproject.toml", "Makefile", ".env.example")


def _is_excluded(rel: str) -> bool:
    parts = rel.split("/")
    for ex in AUDIT_EXCLUDE_DIRS:
        if ex in parts or rel.startswith(ex):
            return True
    return False


def _iter_source_files():
    for d in SCAN_DIRS:
        base = ROOT / d
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if not p.is_file():
                continue
            if p.suffix.lower() not in {".py", ".ts", ".tsx", ".js", ".md",
                                        ".css", ".html", ".json", ".yml", ".yaml"}:
                continue
            rel = str(p.relative_to(ROOT))
            if _is_excluded(rel):
                continue
            yield rel, p
    for f in SCAN_FILES:
        p = ROOT / f
        if p.is_file():
            yield f, p


def _allowed(rel: str) -> bool:
    return any(rel == a or rel.endswith("/" + a) for a in AUDIT_ALLOWLIST)


@pytest.mark.parametrize("pattern", FORBIDDEN_PATTERNS)
def test_forbidden_patterns_absent(pattern: str):
    rx = re.compile(re.escape(pattern), re.IGNORECASE)
    hits: list[str] = []
    for rel, path in _iter_source_files():
        if _allowed(rel):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if rx.search(line):
                hits.append(f"{rel}:{i}: {line.strip()[:100]}")
    assert not hits, (
        f"forbidden pattern {pattern!r} found — zero-API/zero-login policy "
        f"violation:\n" + "\n".join(hits[:10])
    )


def test_registry_requires_key_null():
    """Every registered channel must declare requires_key=None."""
    from tweetxfind.channels import registry_audit

    assert registry_audit() == []


def test_no_credentials_in_env_example():
    env = ROOT / ".env.example"
    if not env.exists():
        pytest.skip("no .env.example")
    text = env.read_text(encoding="utf-8")
    for pat in FORBIDDEN_PATTERNS:
        if pat.startswith("#"):
            continue
        # .env.example may document that keys are NOT used — but must not
        # ship an actual assignment of a forbidden key.
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("#") or not stripped:
                continue
            assert pat.lower() not in stripped.lower(), (
                f".env.example assigns forbidden pattern {pat!r}: {stripped}"
            )


def test_config_requires_key_constant():
    from tweetxfind.config import REQUIRES_KEY

    assert REQUIRES_KEY is None
