"""TelemetryIngress — format-specific fetchers (Report 4, layer 3).

fetch_reuters(): news-sitemap XML → RSS-2.0-shaped dicts.
  * follows the first child of a <sitemapindex>;
  * regex-first for CDATA titles, ElementTree fallback.
fetch_bbc(): plain RSS 2.0.
fetch_from_coordinator(): pull pre-fetched XML (the bandwidth-optimal path —
  used by channels; exists as a first-class function per the briefing).

These are thin, synchronous, and side-effect free: they parse what they are
given. Origin HTTP belongs to StealthClient/Coordinator.
"""

from __future__ import annotations

import html as html_mod
import re
from dataclasses import dataclass
from xml.etree import ElementTree

_CDATA_RE = re.compile(r"<!\[CDATA\[(.*?)\]\]>", re.DOTALL)
_URL_RE = re.compile(r"<loc>\s*(?:<!\[CDATA\[)?\s*(https?://[^<\s\]]+)", re.IGNORECASE)


@dataclass
class FeedItem:
    title: str
    url: str
    published: str | None = None
    source: str = ""


def _clean(text: str | None) -> str:
    if not text:
        return ""
    m = _CDATA_RE.search(text)
    if m:
        text = m.group(1)
    text = html_mod.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def sitemap_to_items(xml_text: str, limit: int = 100) -> list[FeedItem]:
    """Convert a Reuters-style news sitemap (or sitemapindex) to items.

    Regex-first (handles CDATA/ampersand edge cases), ElementTree fallback.
    """
    if not xml_text:
        return []

    # sitemapindex → follow first child
    if "<sitemapindex" in xml_text[:400].lower():
        m = _URL_RE.search(xml_text)
        if m:
            return _FollowRedirect(url=m.group(1))  # type: ignore[return-value]
        return []

    items: list[FeedItem] = []
    # Regex pass: each <url> block
    for block in re.finditer(r"<url>(.*?)</url>", xml_text, re.IGNORECASE | re.DOTALL):
        seg = block.group(1)
        loc = re.search(r"<loc>\s*(?:<!\[CDATA\[)?\s*(https?://[^<\s\]]+)", seg, re.I)
        # title: news:title or <title> inside <news:news>
        title_m = re.search(
            r"<(?:news:)?title>\s*(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?\s*</(?:news:)?title>",
            seg, re.IGNORECASE | re.DOTALL,
        )
        date_m = re.search(
            r"<(?:news:)?publication_date>\s*(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?\s*</(?:news:)?publication_date>",
            seg, re.IGNORECASE | re.DOTALL,
        )
        if loc:
            items.append(
                FeedItem(
                    title=_clean(title_m.group(1) if title_m else ""),
                    url=loc.group(1),
                    published=_clean(date_m.group(1) if date_m else None) or None,
                )
            )
        if len(items) >= limit:
            return items

    if items:
        return items

    # ElementTree fallback
    try:
        root = ElementTree.fromstring(xml_text)
    except ElementTree.ParseError:
        return []
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
          "news": "http://www.google.com/schemas/sitemap-news/0.9"}
    for url_el in root.findall("sm:url", ns)[:limit]:
        loc_el = url_el.find("sm:loc", ns)
        news_el = url_el.find("news:news", ns)
        title = ""
        pub = None
        if news_el is not None:
            t = news_el.find("news:title", ns)
            p = news_el.find("news:publication_date", ns)
            title = (t.text or "").strip() if t is not None else ""
            pub = (p.text or "").strip() if p is not None else None
        if loc_el is not None and loc_el.text:
            items.append(FeedItem(title=title, url=loc_el.text.strip(), published=pub))
    return items


class _FollowRedirect:
    """Sentinel: caller should fetch this URL next (first child of index)."""

    def __init__(self, url: str) -> None:
        self.url = url


def fetch_reuters(xml_text: str) -> list[FeedItem]:
    """Reuters sitemap → items (parsing only; origin HTTP is elsewhere)."""
    result = sitemap_to_items(xml_text)
    if isinstance(result, _FollowRedirect):
        return []  # index-only response: coordinator fetches the child next
    return result


def fetch_bbc(xml_text: str) -> list[FeedItem]:
    """BBC RSS 2.0 → items."""
    if not xml_text:
        return []
    try:
        root = ElementTree.fromstring(xml_text)
    except ElementTree.ParseError:
        return []
    items: list[FeedItem] = []
    for el in root.iter("item"):
        def txt(tag: str) -> str:
            child = el.find(tag)
            return (child.text or "").strip() if child is not None and child.text else ""

        link, title, pub = txt("link"), txt("title"), txt("pubDate")
        if link or title:
            items.append(FeedItem(title=title, url=link, published=pub or None))
    return items


def fetch_from_coordinator(key: str) -> list[FeedItem]:
    """Pull pre-fetched XML from the coordinator cache (zero extra HTTP).

    Dispatch by key: 'reuters' → sitemap converter, 'bbc' → RSS converter.
    """
    from .coordinator import coordinator

    entry = coordinator.feeds.get(key)
    if entry is None or not entry.xml:
        return []
    if key == "reuters":
        return fetch_reuters(entry.xml)
    if key == "bbc":
        return fetch_bbc(entry.xml)
    return []
