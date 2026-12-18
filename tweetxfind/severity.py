"""4-level swarm severity engine: SEVERE > CRITICAL > WARNING > INFO.

Deterministic, local, zero network. Contains the two hard false-positive
guards from the briefing:
  * the bare token `war` never matches (only warfare / armed conflict / ...);
  * a single-source CRITICAL requires >= 2 distinct high-impact hits,
    otherwise it downgrades to WARNING (kills the "trade war" false positive).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

SEVERITY_ORDER = ("INFO", "WARNING", "CRITICAL", "SEVERE")


@dataclass(frozen=True)
class SeverityVerdict:
    level: str
    hits: tuple[str, ...]
    high_impact_hits: int


# Patterns are (regex, level, label). Ordered — first match set wins per level.
_SEVERE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(p, re.IGNORECASE), label)
    for p, label in (
        (r"\bmass[- ]casualt(y|ies)\b", "mass casualty"),
        (r"\bnuclear (attack|strike|weapon|explosion|detonation)\b", "nuclear strike"),
        (r"\brace[d ]?riot(s)?\b", "deadly riot"),
        (r"\bkilled (at least |over |more than )?\d{2,}\b", "mass fatality"),
        (r"\bchemical (weapon|attack|gas)\b", "chemical attack"),
        (r"\bgenocide\b", "genocide"),
        (r"\bcatastrophic (failure|damage|loss)\b", "catastrophic failure"),
        (r"\bdeadliest (attack|explosion|shooting)\b", "deadliest attack"),
    )
)

_HIGH_IMPACT_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(p, re.IGNORECASE), label)
    for p, label in (
        # NOTE: bare `war` is deliberately absent (false-positive guard).
        (r"\bwarfare\b", "warfare"),
        (r"\barmed conflict\b", "armed conflict"),
        (r"\bcivil war\b", "civil war"),
        (r"\bworld war\b", "world war"),
        (r"\bdeclaration of war\b", "declaration of war"),
        (r"\binvasion\b", "invasion"),
        (r"\bmilitary (strike|coup|incursion)\b", "military action"),
        (r"\bcoup d['’]?état\b|\bcoup attempt\b", "coup"),
        (r"\bterrorist (attack|bombing|plot)\b", "terrorist attack"),
        (r"\bearthquake\b.*\b(magnitude [6-9]|[6-9]\.\d)\b|\bmagnitude [6-9](\.\d)?\b", "major earthquake"),
        (r"\btsunami\b", "tsunami"),
        (r"\bstate of emergency\b", "state of emergency"),
        (r"\bmartial law\b", "martial law"),
        (r"\bnuclear (plant|reactor|facility)\b.*\b(emergency|meltdown|leak)\b", "nuclear emergency"),
        (r"\bdeadly (shooting|attack|explosion)\b", "deadly attack"),
        (r"\bhigh[- ]alert\b", "high alert"),
    )
)

_WARNING_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(p, re.IGNORECASE), label)
    for p, label in (
        (r"\bprotest(s|ers|ed)?\b", "protest"),
        (r"\bdemonstration(s)?\b", "demonstration"),
        (r"\bshutdown\b", "shutdown"),
        (r"\bstrike(s|d)?\b(?!\s*force)", "strike action"),
        (r"\bsanction(s|ed)?\b", "sanctions"),
        (r"\brecall(ed)?\b", "recall"),
        (r"\boutage(s)?\b", "outage"),
        (r"\binvestigation(s)?\b", "investigation"),
        (r"\bsanction(s|ed)?\b", "sanctions"),
        (r"\bdelay(s|ed)?\b", "delay"),
        (r"\bescalat(e|ion|ing)\b", "escalation"),
        (r"\bwarning(s)?\b", "warning"),
        (r"\bexpansion\b|\btariff(s)?\b", "trade measure"),
    )
)


def _collect(
    text: str, patterns: tuple[tuple[re.Pattern[str], str], ...]
) -> tuple[str, ...]:
    found: list[str] = []
    for rx, label in patterns:
        if rx.search(text) and label not in found:
            found.append(label)
    return tuple(found)


def assess_severity(text: str, *, single_source: bool = True) -> SeverityVerdict:
    """Classify *text* into one of the four severity levels.

    single_source=True applies the >=2 high-impact guard for CRITICAL.
    """
    body = text or ""
    severe_hits = _collect(body, _SEVERE_PATTERNS)
    high_hits = _collect(body, _HIGH_IMPACT_PATTERNS)
    warning_hits = _collect(body, _WARNING_PATTERNS)

    all_hits = severe_hits + high_hits + warning_hits
    n_high = len(severe_hits) + len(high_hits)

    if severe_hits:
        return SeverityVerdict("SEVERE", all_hits, n_high)

    if high_hits:
        if single_source and n_high < 2:
            # Single high-impact pattern from one source is not enough for
            # CRITICAL (false-positive guard: "trade war", "probe escalation").
            level = "WARNING" if warning_hits else "INFO"
            return SeverityVerdict(level, all_hits, n_high)
        return SeverityVerdict("CRITICAL", all_hits, n_high)

    if warning_hits:
        return SeverityVerdict("WARNING", all_hits, n_high)

    return SeverityVerdict("INFO", all_hits, 0)
