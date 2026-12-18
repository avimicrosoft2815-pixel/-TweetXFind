"""News channels: DDG News, BBC, Reuters, Al Jazeera.

Two discovery paths, both zero-key:
  1. ddgs.news() public news index (own semaphore + pacer, breaker discipline)
  2. Google News RSS per-domain search (site: restricted)
  3. Direct mounting feeds (BBC RSS / Reuters sitemap) via the coordinator
     cache — never hit origins directly when the coordinator is warm.

All date parsing is strict IST; unknown dates are dropped outside 'any'.
"""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime
from xml.etree import ElementTree

import httpx

from .. import engines, ratelimit, timeutil
from ..circuit import breaker
from ..config import BBC_RSS_URL, GOOGLE_NEWS_RSS_URL, REUTERS_SITEMAP_URL
from ..models import SearchResult
from ..query import text_matches_query
from .base import BaseChannel, ChannelContext

log = logging.getLogger(__name__)

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)


# ---------------------------------------------------------------------------
# Shared RSS helpers
# ---------------------------------------------------------------------------

def parse_rss_items(xml_text: str, limit: int = 100) -> list[dict]:
    """Parse RSS 2.0 (or Google News RSS) into plain dicts. Never raises."""
    if not xml_text:
        return []
    try:
        root = ElementTree.fromstring(xml_text)
    except ElementTree.ParseError:
        # CDATA edge cases: fall back to a lenient regex extraction
        return _regex_rss_items(xml_text, limit)

    items: list[dict] = []
    for item in root.iter("item"):
        def txt(tag: str) -> str:
            el = item.find(tag)
            return (el.text or "").strip() if el is not None and el.text else ""

        link = txt("link")
        title = txt("title")
        pub = txt("pubDate")
        source_el = item.find("source")
        source = (source_el.text or "").strip() if source_el is not None and source_el.text else ""
        if link or title:
            items.append(
                {"url": link, "title": title, "date": pub, "source": source}
            )
        if len(items) >= limit:
            break
    return items


def _regex_rss_items(xml_text: str, limit: int) -> list[dict]:
    items: list[dict] = []
    for m in re.finditer(
        r"<item[^>]*>(.*?)</item>", xml_text, re.IGNORECASE | re.DOTALL
    ):
        block = m.group(1)

        def grab(tag: str) -> str:
            mm = re.search(
                rf"<{tag}[^>]*>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</{tag}>",
                block,
                re.IGNORECASE | re.DOTALL,
            )
            return mm.group(1).strip() if mm else ""

        link, title, pub = grab("link"), grab("title"), grab("pubDate")
        if link or title:
            items.append({"url": link, "title": title, "date": pub, "source": ""})
        if len(items) >= limit:
            break
    return items


def _extract_domain(url: str) -> str:
    m = re.search(r"https?://(?:www\.)?([^/]+)", url or "")
    return m.group(1).lower() if m else ""


# ---------------------------------------------------------------------------
# ddgs news channel
# ---------------------------------------------------------------------------

class DDGNewsChannel(BaseChannel):
    name = "ddg_news"
    label = "DuckDuckGo News"
    source = "News index"
    requires_key = None

    async def run(self, ctx: ChannelContext) -> int:
        if not breaker.allow("news:ddg"):
            return 0
        sem = ratelimit.ddg_sem()
        async with sem:
            await ratelimit.DDG_PACER.wait()
            res = await asyncio.to_thread(
                engines.search_news,
                ctx.plan.q_search,
                max_results=min(ctx.depth * 2, 60),
                page=1,
                timelimit=self._timelimit(ctx.window),
            )
        if not res.hits:
            return 0

        emitted = 0
        seen: set[str] = set()
        for h in res.hits:
            url = str(h.get("url") or h.get("href") or "")
            if not url or url in seen:
                continue
            seen.add(url)
            published = timeutil.parse_published_ist(h.get("date"))
            if not timeutil.is_within_ist_window(
                published, ctx.window, now=ctx.now_ist
            ):
                continue
            title = str(h.get("title") or "")
            snippet = str(h.get("body") or h.get("excerpt") or "")
            if not text_matches_query(f"{title} {snippet}", ctx.plan):
                if ctx.plan.core_tokens:
                    continue
            ctx.emit(
                SearchResult(
                    url=url,
                    canonical_url=url,
                    title=title,
                    snippet=snippet,
                    channel=self.name,
                    source=self.label,
                    published_at=published,
                    published_raw=str(h.get("date") or "") or None,
                    engine="ddgs.news",
                )
            )
            emitted += 1
            if emitted >= ctx.depth:
                break
        return emitted

    @staticmethod
    def _timelimit(window: str) -> str | None:
        return {"24h": "d", "7d": "w", "10d": "w", "30d": "m", "any": None}.get(window)


# ---------------------------------------------------------------------------
# Google News RSS channel (per-domain)
# ---------------------------------------------------------------------------

class GoogleNewsDomainChannel(BaseChannel):
    """site-restricted Google News RSS search (zero-key public endpoint)."""

    site: str = ""
    name = "gn_news"
    label = "News"
    requires_key = None

    def _gn_query(self, ctx: ChannelContext) -> str:
        return f"site:{self.site} {ctx.plan.q_search}"

    async def run(self, ctx: ChannelContext) -> int:
        url = GOOGLE_NEWS_RSS_URL
        params = {
            "q": self._gn_query(ctx),
            "hl": "en-US",
            "gl": "US",
            "ceid": "US:en",
        }
        xml_text = await self._fetch_rss(url, params)
        if not xml_text:
            return 0

        emitted = 0
        seen: set[str] = set()
        for item in parse_rss_items(xml_text, limit=ctx.depth * 2):
            link = item["url"]
            if not link or link in seen:
                continue
            seen.add(link)
            published = timeutil.parse_published_ist(item.get("date"))
            if not timeutil.is_within_ist_window(
                published, ctx.window, now=ctx.now_ist
            ):
                continue
            title = item.get("title") or ""
            if not text_matches_query(title, ctx.plan):
                if ctx.plan.core_tokens:
                    continue
            ctx.emit(
                SearchResult(
                    url=link,
                    canonical_url=link,
                    title=title,
                    snippet="",
                    channel=self.name,
                    source=item.get("source") or self.label,
                    published_at=published,
                    published_raw=item.get("date"),
                    engine="google-news-rss",
                )
            )
            emitted += 1
            if emitted >= ctx.depth:
                break
        return emitted

    async def _fetch_rss(self, url: str, params: dict) -> str | None:
        """Shared Google News fetch with breaker discipline. Never raises."""
        key = "rss:google-news"
        if not breaker.allow(key):
            return None
        try:
            async with httpx.AsyncClient(
                timeout=8.0, http2=False, follow_redirects=True,
                headers={"User-Agent": _USER_AGENT},
            ) as client:
                resp = await client.get(url, params=params)
        except Exception as exc:  # noqa: BLE001
            breaker.record_error(key, type(exc).__name__)
            return None
        body = resp.text[:2000] if resp.text else ""
        from ..circuit import looks_like_challenge

        challenge = looks_like_challenge(resp.status_code, body)
        if challenge and resp.status_code in (429, 503, 401, 403):
            breaker.record_captcha(key, challenge)
            return None
        if resp.status_code != 200:
            breaker.record_error(key, f"http {resp.status_code}")
            return None
        breaker.record_success(key)
        return resp.text


# ---------------------------------------------------------------------------
# Direct mounting channels (coordinator-backed)
# ---------------------------------------------------------------------------

class DirectMountChannel(BaseChannel):
    """BBC / Reuters via the coordinator feed cache (Solution C).

    The coordinator owns ALL origin HTTP; this channel only filters the
    cached XML by keyword + window. Cold cache → single on-demand refresh.
    """

    site_domain: str = ""
    name = "direct"
    label = "Direct feed"
    requires_key = None

    async def run(self, ctx: ChannelContext) -> int:
        from ..mounting.coordinator import coordinator

        xml_text = await coordinator.ensure_feed(self.feed_key())
        if not xml_text:
            return 0
        items = parse_rss_items(xml_text, limit=200)
        emitted = 0
        seen: set[str] = set()
        for item in items:
            link = item.get("url") or ""
            if not link or link in seen:
                continue
            if self.site_domain and self.site_domain not in _extract_domain(link):
                # Reuters sitemap contains reuters.com only; keep the guard
                # for feeds that syndicate partners.
                if self.site_domain.split(".")[-2] not in link:
                    continue
            seen.add(link)
            published = timeutil.parse_published_ist(item.get("date"))
            if not timeutil.is_within_ist_window(
                published, ctx.window, now=ctx.now_ist
            ):
                continue
            title = item.get("title") or ""
            if not text_matches_query(title, ctx.plan):
                if ctx.plan.core_tokens:
                    continue
            ctx.emit(
                SearchResult(
                    url=link,
                    canonical_url=link,
                    title=title,
                    snippet="",
                    channel=self.name,
                    source=item.get("source") or self.label,
                    published_at=published,
                    published_raw=item.get("date"),
                    engine="mounting",
                )
            )
            emitted += 1
            if emitted >= ctx.depth:
                break
        return emitted

    def feed_key(self) -> str:
        return self.name


class BBCChannel(DirectMountChannel):
    name = "bbc"
    label = "BBC"
    source = "BBC"
    site_domain = "bbc.co.uk"
    requires_key = None

    async def run(self, ctx: ChannelContext) -> int:
        # Union path: Google News site: search ∪ direct mount.
        gn = BBCGoogleNews()
        n1 = await gn.run(ctx)
        n2 = await super().run(ctx)
        return n1 + n2


class BBCGoogleNews(GoogleNewsDomainChannel):
    name = "bbc"
    label = "BBC"
    site = "bbc.co.uk"
    requires_key = None


class ReutersChannel(DirectMountChannel):
    name = "reuters"
    label = "Reuters"
    source = "Reuters"
    site_domain = "reuters.com"
    requires_key = None

    async def run(self, ctx: ChannelContext) -> int:
        gn = ReutersGoogleNews()
        n1 = await gn.run(ctx)
        n2 = await super().run(ctx)
        return n1 + n2


class ReutersGoogleNews(GoogleNewsDomainChannel):
    name = "reuters"
    label = "Reuters"
    site = "reuters.com"
    requires_key = None


class AlJazeeraChannel(GoogleNewsDomainChannel):
    name = "aljazeera"
    label = "Al Jazeera"
    source = "Al Jazeera"
    site = "aljazeera.com"
    requires_key = None
