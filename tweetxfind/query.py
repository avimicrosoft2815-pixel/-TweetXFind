"""Query understanding: turn a raw search-bar keyword into engine + scorer inputs.

understand_query(q) -> QueryPlan
  q_search     : the string sent to discovery engines (original, trimmed)
  core_tokens  : lowercase significant tokens used by BM25 + severity
  phrases      : quoted multi-word chunks preserved as phrases
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_STOPWORDS = frozenset(
    """
    a an the and or but if then else when while of in on at to for from by with
    about as into over after before between through during under above below up
    down out off again further once here there all any both each few more most
    other some such no nor not only own same so than too very can will just should
    now is are was were be been being have has had do does did doing
    """.split()
)

_QUOTED_RE = re.compile(r'"([^"]{2,80})"')
_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9'’-]*", re.IGNORECASE)


@dataclass(frozen=True)
class QueryPlan:
    q_search: str
    core_tokens: tuple[str, ...]
    phrases: tuple[str, ...] = field(default_factory=tuple)

    @property
    def is_phrase_query(self) -> bool:
        return len(self.phrases) > 0


def _significant(tokens: list[str]) -> tuple[str, ...]:
    seen: list[str] = []
    for t in tokens:
        t = t.lower().strip("'’-")
        if len(t) < 2 or t in _STOPWORDS or t.isdigit():
            continue
        if t not in seen:
            seen.append(t)
    return tuple(seen)


def understand_query(q: str) -> QueryPlan:
    """Build the query plan. Never raises on odd input (falls back to raw)."""
    raw = (q or "").strip()
    if not raw:
        return QueryPlan(q_search="", core_tokens=())

    phrases = tuple(p.strip() for p in _QUOTED_RE.findall(raw) if p.strip())

    # Engine-facing query: collapse whitespace, keep quotes for phrase engines.
    q_search = re.sub(r"\s+", " ", raw)

    # Token stream: quoted phrases contribute their inner words as a unit;
    # everything else tokenizes normally. Stopwords inside a phrase are kept
    # for phrase matching but dropped from the significance list.
    stripped = _QUOTED_RE.sub(" ", raw)
    tokens = _TOKEN_RE.findall(stripped)
    phrase_tokens: list[str] = []
    for p in phrases:
        phrase_tokens.extend(_TOKEN_RE.findall(p))

    core = _significant(list(tokens) + phrase_tokens)
    if not core:
        # Query was all stopwords/digits — keep at least the raw words so BM25
        # has something to chew on instead of scoring everything zero.
        fallback = _significant(_TOKEN_RE.findall(raw)) or tuple(
            w.lower() for w in _TOKEN_RE.findall(raw)[:4]
        )
        core = fallback

    return QueryPlan(q_search=q_search, core_tokens=core, phrases=phrases)


def text_matches_query(text: str, plan: QueryPlan) -> bool:
    """Cheap relevance guard: at least one core token or phrase present."""
    if not plan.core_tokens and not plan.phrases:
        return True
    lower = (text or "").lower()
    for p in plan.phrases:
        if p.lower() in lower:
            return True
    return any(t in lower for t in plan.core_tokens)
