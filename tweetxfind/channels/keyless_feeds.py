"""Two documented keyless channels: GDELT DOC 2.0 (news) and Mastodon public timelines.

Both use only public, documented read endpoints with no key, no login, and no cookies.
Neither channel solves challenges, rotates routes, or uses Tor or proxies. Each one:
  * honours its own circuit breaker before any call;
  * paces requests (GDELT asks for one request every 5 seconds);
  * treats 401, 403, 429, a non-JSON body, or a network error as a status, never a crash;
  * applies the IST window filter before emitting.

Network access goes through `_get_json`, so tests replace it with fixtures.
"""

from __future__ import annotations

import asyncio
import html
import logging
import re
from datetime import datetime, timezone

import httpx

from .. import timeutil
from ..circuit import breaker
from ..config import (
    GDELT_DOC_URL,
    GDELT_MAX_RECORDS,
    GDELT_MIN_INTERVAL_S,
    MASTODON_INSTANCES,
    MASTODON_LIMIT,
    MASTODON_MAX_TAGS,
)
from ..models import SearchResult
from ..query import text_matches_query
from ..ratelimit import Pacer
from .base import BaseChannel, ChannelContext

log = logging.getLogger(__name__)

_USER_AGENT = "ENGN-F1/1.0 (open-web keyword search; public read only)"
_TIMEOUT_S = 8.0

GDELT_PACER = Pacer(GDELT_MIN_INTERVAL_S)


class FeedError(Exception):
    """A status that the channel reports instead of raising (never shown as a crash)."""

    def __init__(self, status: str, detail: str = "") -> None:
        super().__init__(f"{status}: {detail}")
        self.status = status
        self.detail = detail


def _get_json(url: str, params: dict[str, str | int] | None = None) -> object:
    """One public GET. Raises FeedError with a short status on every failure."""
    try:
        with httpx.Client(timeout=_TIMEOUT_S, headers={"User-Agent": _USER_AGENT}) as client:
            r = client.get(url, params=params)
    except httpx.HTTPError as exc:
        raise FeedError("network", type(exc).__name__) from exc
    if r.status_code == 429:
        raise FeedError("rate_limited", "HTTP 429")
    if r.status_code in (401, 403):
        raise FeedError("refused", f"HTTP {r.status_code}")
    if r.status_code != 200:
        raise FeedError("http_error", f"HTTP {r.status_code}")
    try:
        return r.json()
    except ValueError as exc:
        # GDELT answers a rejected query with plain text, not JSON.
        raise FeedError("bad_response", "body is not JSON") from exc


def _strip_html(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()


# ---------------------------------------------------------------------------
# GDELT DOC 2.0
# ---------------------------------------------------------------------------

def gdelt_timespan(window: str) -> str:
    """Map our window to a GDELT timespan. GDELT keeps only the last three months."""
    return {
        "24h": "24h",
        "48h": "7d",
        "72h": "7d",
        "7d": "7d",
        "10d": "2w",
        "30d": "3m",
        "any": "3m",
    }.get(window, "24h")


def parse_gdelt_seendate(value: str | None) -> datetime | None:
    """GDELT seendate is UTC in the form 20261221T080500Z."""
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


class GdeltNewsChannel(BaseChannel):
    name = "gdelt"
    label = "GDELT News"
    source = "GDELT DOC 2.0"
    requires_key = None

    async def run(self, ctx: ChannelContext) -> int:
        if not breaker.allow("news:gdelt"):
            return 0
        terms = " ".join(ctx.plan.core_tokens) if ctx.plan.core_tokens else ctx.plan.q_search
        terms = (terms or "").strip()
        if not terms:
            return 0
        params = {
            "query": f"{terms} sourcelang:english" if ctx.plan.core_tokens else terms,
            "mode": "ArtList",
            "format": "json",
            "timespan": gdelt_timespan(ctx.window),
            "maxrecords": min(max(ctx.depth, 1), GDELT_MAX_RECORDS),
            "sort": "DateDesc",
        }
        await GDELT_PACER.wait()
        try:
            data = await asyncio.to_thread(_get_json, GDELT_DOC_URL, params)
        except FeedError as exc:
            breaker.record_error("news:gdelt", exc.status)
            log.info("gdelt: %s %s", exc.status, exc.detail)
            return 0
        breaker.record_success("news:gdelt")
        return self._emit(ctx, data)

    def _emit(self, ctx: ChannelContext, data: object) -> int:
        articles = data.get("articles") if isinstance(data, dict) else None
        if not isinstance(articles, list):
            return 0
        emitted = 0
        seen: set[str] = set()
        for a in articles:
            if not isinstance(a, dict):
                continue
            url = str(a.get("url") or "")
            if not url or url in seen:
                continue
            seen.add(url)
            published = timeutil.parse_published_ist(parse_gdelt_seendate(a.get("seendate")))
            if not timeutil.is_within_ist_window(published, ctx.window, now=ctx.now_ist):
                continue
            title = str(a.get("title") or "")
            domain = str(a.get("domain") or "")
            if not text_matches_query(f"{title} {domain}", ctx.plan) and ctx.plan.core_tokens:
                continue
            ctx.emit(SearchResult(
                url=url,
                canonical_url=url,
                title=title,
                snippet=domain,
                channel=self.name,
                source=self.label,
                published_at=published,
                published_raw=str(a.get("seendate") or "") or None,
                engine="gdelt",
            ))
            emitted += 1
            if emitted >= ctx.depth:
                break
        return emitted


# ---------------------------------------------------------------------------
# Mastodon public hashtag timelines
# ---------------------------------------------------------------------------

def hashtags_for(core_tokens: list[str], limit: int = MASTODON_MAX_TAGS) -> list[str]:
    """Turn query tokens into hashtag slugs (letters and digits only, lowercase)."""
    tags: list[str] = []
    for tok in core_tokens:
        slug = re.sub(r"[^0-9a-z]", "", tok.lower())
        if slug and slug not in tags:
            tags.append(slug)
        if len(tags) >= limit:
            break
    return tags


class MastodonPublicChannel(BaseChannel):
    name = "mastodon"
    label = "Mastodon"
    source = "Mastodon public timelines"
    requires_key = None

    async def run(self, ctx: ChannelContext) -> int:
        tags = hashtags_for(ctx.plan.core_tokens)
        if not tags:
            return 0
        emitted = 0
        seen: set[str] = set()
        for instance in MASTODON_INSTANCES:
            key = f"social:mastodon:{instance}"
            if not breaker.allow(key):
                continue
            for tag in tags:
                if emitted >= ctx.depth:
                    break
                url = f"https://{instance}/api/v1/timelines/tag/{tag}"
                try:
                    data = await asyncio.to_thread(
                        _get_json, url, {"limit": min(MASTODON_LIMIT, ctx.depth)}
                    )
                except FeedError as exc:
                    breaker.record_error(key, exc.status)
                    log.info("mastodon %s #%s: %s", instance, tag, exc.status)
                    break
                breaker.record_success(key)
                emitted += self._emit(ctx, instance, data, seen, emitted)
            if emitted >= ctx.depth:
                break
        return emitted

    def _emit(self, ctx: ChannelContext, instance: str, data: object,
              seen: set[str], already: int) -> int:
        if not isinstance(data, list):
            return 0
        added = 0
        for s in data:
            if not isinstance(s, dict):
                continue
            link = str(s.get("url") or s.get("uri") or "")
            if not link or link in seen:
                continue
            seen.add(link)
            published = timeutil.parse_published_ist(str(s.get("created_at") or "") or None)
            if not timeutil.is_within_ist_window(published, ctx.window, now=ctx.now_ist):
                continue
            body = _strip_html(str(s.get("content") or ""))
            account = s.get("account") if isinstance(s.get("account"), dict) else {}
            acct = str(account.get("acct") or "")
            if not text_matches_query(body, ctx.plan) and ctx.plan.core_tokens:
                continue
            ctx.emit(SearchResult(
                url=link,
                canonical_url=link,
                title=f"@{acct} on {instance}" if acct else instance,
                snippet=body[:400],
                channel=self.name,
                source=self.label,
                published_at=published,
                published_raw=str(s.get("created_at") or "") or None,
                engine=instance,
            ))
            added += 1
            if already + added >= ctx.depth:
                break
        return added
