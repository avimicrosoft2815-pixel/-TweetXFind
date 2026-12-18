"""ddgs wrapper — the single zero-API discovery surface.

All engine calls funnel through here so that:
  * tests inject a fake `search_fn` (no live network in CI);
  * CAPTCHA/challenge detection runs uniformly (detect → breaker → drop);
  * empty results are recorded as empty, NEVER as breaker strikes.

ddgs is synchronous → callers must run these via asyncio.to_thread.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .circuit import breaker, looks_like_challenge

# Injectable seam for tests: (backend, query, kwargs) -> list[dict]
SearchFn = Callable[[str, str, dict[str, Any]], list[dict[str, Any]]]


@dataclass
class EngineResult:
    hits: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None
    captcha: str | None = None
    empty: bool = False
    breaker_opened: bool = False   # this call opened the breaker
    breaker_open: bool = False     # breaker was already open (call skipped)


def _default_search_fn(backend: str, query: str, kwargs: dict[str, Any]) -> list[dict[str, Any]]:
    from ddgs import DDGS

    with DDGS() as ddgs:
        return ddgs.text(query, backend=backend, **kwargs) or []


_search_fn: SearchFn = _default_search_fn


def set_search_fn(fn: SearchFn | None) -> None:
    """Test seam: replace the engine transport (None restores the real one)."""
    global _search_fn
    _search_fn = fn or _default_search_fn


def get_search_fn() -> SearchFn:
    return _search_fn


def search_backend(
    backend: str,
    query: str,
    *,
    max_results: int = 30,
    page: int = 1,
    timelimit: str | None = None,
    region: str = "us-en",
    safesearch: str = "off",
) -> EngineResult:
    """One bounded engine call with breaker bookkeeping.

    Returns EngineResult; never raises — errors are classified and returned.
    """
    backend_key = f"text:{backend}"
    if not breaker.allow(backend_key):
        return EngineResult(error="breaker_open", breaker_open=True)

    kwargs: dict[str, Any] = {
        "max_results": max_results,
        "page": page,
        "region": region,
        "safesearch": safesearch,
    }
    if timelimit:
        kwargs["timelimit"] = timelimit

    try:
        raw = _search_fn(backend, query, kwargs)
    except Exception as exc:  # noqa: BLE001 — engines raise many types
        name = type(exc).__name__
        msg = str(exc)
        lowered = f"{name} {msg}".lower()
        # Challenge detection on raised exceptions too (some engines raise on 429).
        if any(m in lowered for m in ("captcha", "unusual traffic", "sorry/index",
                                      "g-recaptcha", "verify you are human",
                                      "anubis", "ratelimit", "rate limit")):
            opened = breaker.record_captcha(backend_key, f"{name}: {msg[:120]}")
            return EngineResult(captcha=f"{name}: {msg[:120]}", breaker_opened=opened, breaker_open=opened)
        if "no results" in lowered or "not found" in lowered:
            # Empty is NOT an error (ddgs 'No results found.' must never strike).
            breaker.record_success(backend_key)
            return EngineResult(empty=True)
        opened = breaker.record_error(backend_key, f"{name}: {msg[:120]}")
        return EngineResult(error=f"{name}: {msg[:120]}", breaker_opened=opened, breaker_open=opened)

    if raw is None:
        breaker.record_success(backend_key)
        return EngineResult(empty=True)

    # Challenge detection on response bodies (defensive: some paths return
    # challenge HTML inside a 200 list payload via 'href' etc.).
    joined = " ".join(str(v) for r in raw[:3] for v in r.values()).lower()
    challenge = looks_like_challenge(None, joined)
    if challenge and any(m in joined for m in ("captcha", "unusual traffic",
                                               "g-recaptcha", "verify you are human",
                                               "anubis")):
        opened = breaker.record_captcha(backend_key, challenge)
        return EngineResult(captcha=challenge, breaker_opened=opened, breaker_open=opened)

    breaker.record_success(backend_key)
    if not raw:
        return EngineResult(empty=True)

    hits = [r for r in raw if isinstance(r, dict) and (r.get("href") or r.get("url"))]
    return EngineResult(hits=hits, empty=not hits)


def search_news(
    query: str,
    *,
    max_results: int = 30,
    page: int = 1,
    timelimit: str | None = None,
    region: str = "us-en",
) -> EngineResult:
    """ddgs.news() wrapper with the same breaker discipline."""
    backend_key = "news:ddg"
    if not breaker.allow(backend_key):
        return EngineResult(error="breaker_open", breaker_open=True)

    def _news(backend: str, q: str, kw: dict[str, Any]) -> list[dict[str, Any]]:
        from ddgs import DDGS

        with DDGS() as ddgs:
            return ddgs.news(q, **kw) or []

    kwargs: dict[str, Any] = {
        "max_results": max_results,
        "page": page,
        "region": region,
        "safesearch": "off",
    }
    if timelimit:
        kwargs["timelimit"] = timelimit

    # Reuse the injectable seam: news uses its own default unless tests set
    # a combined fake via set_search_fn with backend "news".
    fn = _search_fn
    try:
        raw = fn("news", query, kwargs) if fn is not _default_search_fn else _news("news", query, kwargs)
    except Exception as exc:  # noqa: BLE001
        name, msg = type(exc).__name__, str(exc)
        lowered = f"{name} {msg}".lower()
        if "no results" in lowered:
            breaker.record_success(backend_key)
            return EngineResult(empty=True)
        if any(m in lowered for m in ("captcha", "ratelimit", "rate limit",
                                      "unusual traffic")):
            opened = breaker.record_captcha(backend_key, f"{name}: {msg[:120]}")
            return EngineResult(captcha=f"{name}: {msg[:120]}", breaker_opened=opened, breaker_open=opened)
        opened = breaker.record_error(backend_key, f"{name}: {msg[:120]}")
        return EngineResult(error=f"{name}: {msg[:120]}", breaker_opened=opened, breaker_open=opened)

    breaker.record_success(backend_key)
    if not raw:
        return EngineResult(empty=True)
    hits = [r for r in raw if isinstance(r, dict) and (r.get("url") or r.get("href"))]
    return EngineResult(hits=hits, empty=not hits)


def available_text_backends() -> tuple[str, ...]:
    """Backends we route to (must exist in ddgs 9.x ENGINES['text'])."""
    return ("yahoo", "brave", "duckduckgo", "startpage", "mojeek")
