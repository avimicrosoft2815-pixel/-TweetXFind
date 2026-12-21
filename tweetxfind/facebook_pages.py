"""Facebook Page channel: official Graph API, Page-scoped, behind an explicit opt-in.

Scope and status
----------------
* Reads only what Meta's approved features allow: Pages found through the Pages Search API,
  and their public feed posts, under Page Public Content Access (PPCA).
* It is NOT registered in tweetxfind.channels. The product's default channel set stays zero-key.
  Callers use `search_pages(...)` directly, and only when they have decided to run it.
* It needs an app access token from the environment (FACEBOOK_ACCESS_TOKEN). The token is never
  stored in the repository, never logged, and never sent to a browser.
* Without a token it returns status "not_configured" and makes no call.
* Without approval for the feature, Meta returns a permission error, which maps to "not_approved".

Hard limits (not bypassed here)
-------------------------------
* No session cookies, no logged in browser, no scraping of facebook.com.
* No challenge solving, no proxies, no Tor.
* On a rate limit the channel stops and reports "rate_limited". It does not retry around it.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import httpx

from . import timeutil

GRAPH_HOST = "https://graph.facebook.com"
#: Current Graph API version (Data365, Dec 2026). Override with FACEBOOK_GRAPH_VERSION.
DEFAULT_GRAPH_VERSION = "v27.0"
TOKEN_ENV = "FACEBOOK_ACCESS_TOKEN"
VERSION_ENV = "FACEBOOK_GRAPH_VERSION"
TIMEOUT_S = 8.0
MAX_PAGES = 25
MAX_POSTS_PER_PAGE = 25
PAGE_FIELDS = "id,name,link,verification_status"
POST_FIELDS = "id,message,created_time,permalink_url"

#: Graph error codes mapped to statuses. Codes come from Meta's error reference and
#: from documented Pages API throttling (4, 17, 32, 613, 80001).
RATE_CODES = {4, 17, 32, 613, 80001}
TOKEN_CODES = {190}
PERMISSION_CODES = {10, 200, 299}


@dataclass
class FbResult:
    status: str                       # ok | not_configured | not_approved | rate_limited | token_invalid | error | empty
    pages_checked: int = 0
    posts: list[dict[str, Any]] = field(default_factory=list)
    detail: str = ""
    graph_version: str = ""


class GraphError(Exception):
    def __init__(self, status: str, detail: str) -> None:
        super().__init__(f"{status}: {detail}")
        self.status = status
        self.detail = detail


def graph_version() -> str:
    return os.environ.get(VERSION_ENV, "").strip() or DEFAULT_GRAPH_VERSION


def access_token() -> str:
    """Read the token at call time only. Empty string means not configured."""
    return os.environ.get(TOKEN_ENV, "").strip()


def classify_error(payload: dict[str, Any], http_status: int) -> tuple[str, str]:
    """Map a Graph error body to (status, detail). Never returns a secret."""
    err = payload.get("error") if isinstance(payload, dict) else None
    if not isinstance(err, dict):
        return "error", f"HTTP {http_status}"
    code = err.get("code")
    msg = str(err.get("message") or "")[:160]
    if code in RATE_CODES or http_status == 429:
        return "rate_limited", f"code {code}"
    if code in TOKEN_CODES:
        return "token_invalid", f"code {code}"
    if code in PERMISSION_CODES:
        return "not_approved", f"code {code}: {msg}"
    return "error", f"code {code}: {msg}"


def _default_get(url: str, params: dict[str, str]) -> tuple[int, dict[str, Any], str]:
    with httpx.Client(timeout=TIMEOUT_S) as client:
        r = client.get(url, params=params)
    try:
        body = r.json()
    except ValueError:
        body = {}
    return r.status_code, body if isinstance(body, dict) else {}, r.headers.get("facebook-api-version", "")


Getter = Callable[[str, dict[str, str]], tuple[int, dict[str, Any], str]]


def _call(get: Getter, path: str, params: dict[str, str], version: str) -> dict[str, Any]:
    url = f"{GRAPH_HOST}/{version}/{path.lstrip('/')}"
    status_code, body, _ = get(url, params)
    if status_code != 200 or "error" in body:
        status, detail = classify_error(body, status_code)
        raise GraphError(status, detail)
    return body


def _parse_created(value: str | None) -> datetime | None:
    if not value:
        return None
    # Graph returns ISO 8601 with offset, e.g. 2026-12-20T10:15:00+0000
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S.%f%z"):
        try:
            return datetime.strptime(value, fmt).astimezone(timezone.utc)
        except ValueError:
            continue
    return None


def _window_cutoff(window: str, now: datetime) -> datetime | None:
    hours = timeutil.window_delta_hours(window)
    if hours is None:
        return None
    return now - timedelta(hours=hours)


def search_pages(
    query: str,
    window: str = "7d",
    *,
    token: str | None = None,
    get: Getter | None = None,
    now: datetime | None = None,
    max_pages: int = MAX_PAGES,
    max_posts_per_page: int = MAX_POSTS_PER_PAGE,
) -> FbResult:
    """Search approved Pages for `query` and return their recent public posts that match.

    Steps:
      1. GET /pages/search?q=...  (Pages Search API, under PPCA)
      2. For each Page: GET /{page-id}/feed  (public Page posts, under PPCA)
      3. Keep posts inside the window whose text contains the query terms.
    """
    tok = access_token() if token is None else token
    if not tok:
        return FbResult(status="not_configured", detail=f"set {TOKEN_ENV} on the server")
    q = (query or "").strip()
    if not q:
        return FbResult(status="empty", detail="no query")

    version = graph_version()
    getter = get or _default_get
    now_utc = now or datetime.now(timezone.utc)
    cutoff = _window_cutoff(window, now_utc)
    terms = [t.lower() for t in q.split() if t.strip()]

    try:
        found = _call(getter, "pages/search",
                      {"q": q, "fields": PAGE_FIELDS, "access_token": tok}, version)
        pages = [p for p in (found.get("data") or []) if isinstance(p, dict)][:max_pages]
        posts: list[dict[str, Any]] = []
        seen: set[str] = set()
        checked = 0
        for page in pages:
            page_id = str(page.get("id") or "")
            if not page_id:
                continue
            checked += 1
            feed = _call(getter, f"{page_id}/feed",
                         {"fields": POST_FIELDS, "limit": str(max_posts_per_page),
                          "access_token": tok}, version)
            for post in feed.get("data") or []:
                if not isinstance(post, dict):
                    continue
                pid = str(post.get("id") or "")
                if not pid or pid in seen:
                    continue
                seen.add(pid)
                created = _parse_created(post.get("created_time"))
                if cutoff is not None and (created is None or created < cutoff):
                    continue
                text = str(post.get("message") or "")
                if terms and not all(t in text.lower() for t in terms):
                    continue
                posts.append({
                    "id": pid,
                    "url": str(post.get("permalink_url") or ""),
                    "text": text[:500],
                    "created_at": created.isoformat() if created else None,
                    "page_name": str(page.get("name") or ""),
                    "page_link": str(page.get("link") or ""),
                    "verified": str(page.get("verification_status") or ""),
                })
    except GraphError as exc:
        return FbResult(status=exc.status, detail=exc.detail, graph_version=version)
    except httpx.HTTPError as exc:
        return FbResult(status="error", detail=type(exc).__name__, graph_version=version)

    status = "ok" if posts else "empty"
    return FbResult(status=status, pages_checked=checked, posts=posts,
                    detail=f"{len(posts)} posts from {checked} Pages", graph_version=version)
