"""3-tier X/Twitter hydration — full post context with zero login.

Tier 1  api.fxtwitter.com/status/{id}          (3.5s)
Tier 2  cdn.syndication.twimg.com/tweet-result (3.5s, base-36 token)
Tier 3  publish.twitter.com/oembed             (3.0s)
Tier 4  discovery snippet (caller-side fallback, hydrated=False)

Batches of 5, 0.25s between batches, 20-min TTL cache in the store.
Every transport is injectable for tests — the suite never hits the network.
"""

from __future__ import annotations

import html as html_mod
import math
import re
import time
from dataclasses import dataclass
from typing import Any, Callable

import httpx

from .config import (
    X_FXTWITTER_TIMEOUT_S,
    X_HYDRATION_BATCH,
    X_HYDRATION_BATCH_PAUSE_S,
    X_HYDRATION_TTL_S,
    X_OEMBED_TIMEOUT_S,
    X_SYNDICATION_TIMEOUT_S,
)
from .store import Store, get_store

# Injectable transport: (url, timeout) -> httpx.Response-like (status_code, text, json)
Transport = Callable[[str, float], "httpx.Response"]

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def _strip_html(fragment: str) -> str:
    text = html_mod.unescape(fragment or "")
    text = _TAG_RE.sub(" ", text)
    return _WS_RE.sub(" ", text).strip()


def syndication_token(tweet_id: int | str) -> str:
    """Token for the X syndication CDN: base-36 of ((id / 1e15) * pi),
    with '0' and '.' stripped (publicly documented community formula)."""
    tid = int(tweet_id)
    x = (tid / 1e15) * math.pi
    # base-36 encode with fractional digits (matches JS toString(36) length
    # needed for token validity; failures fall to tier 3 anyway).
    alphabet = "0123456789abcdefghijklmnopqrstuvwxyz"
    n = int(x)
    frac = x - n
    out = ""
    if n == 0:
        out = "0"
    else:
        while n:
            n, r = divmod(n, 36)
            out = alphabet[r] + out
    if frac:
        out += "."
        for _ in range(11):
            frac *= 36
            digit = int(frac)
            out += alphabet[digit]
            frac -= digit
            if frac == 0:
                break
    return out.replace("0", "").replace(".", "")


@dataclass
class HydratedPost:
    tweet_id: str
    text: str | None = None
    display_name: str | None = None
    screen_name: str | None = None
    avatar_url: str | None = None
    likes: int | None = None
    retweets: int | None = None
    replies: int | None = None
    views: int | None = None
    created_at: str | None = None
    tier: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "tweet_id": self.tweet_id,
            "text": self.text,
            "display_name": self.display_name,
            "screen_name": self.screen_name,
            "avatar_url": self.avatar_url,
            "likes": self.likes,
            "retweets": self.retweets,
            "replies": self.replies,
            "views": self.views,
            "created_at": self.created_at,
            "tier": self.tier,
        }


def _default_transport(url: str, timeout: float) -> httpx.Response:
    # http2 disabled: HTTP/2 fingerprints are a bot signal (Report 4).
    with httpx.Client(timeout=timeout, http2=False, follow_redirects=True) as client:
        return client.get(url)


_transport: Transport = _default_transport


def set_transport(fn: Transport | None) -> None:
    """Test seam: replace the HTTP transport (None restores the real one)."""
    global _transport
    _transport = fn or _default_transport


def _to_int(v: Any) -> int | None:
    if v is None:
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return int(v)
    s = str(v).strip().replace(",", "")
    if s.endswith("K"):
        try:
            return int(float(s[:-1]) * 1_000)
        except ValueError:
            return None
    if s.endswith("M"):
        try:
            return int(float(s[:-1]) * 1_000_000)
        except ValueError:
            return None
    if s.endswith("B"):
        try:
            return int(float(s[:-1]) * 1_000_000_000)
        except ValueError:
            return None
    try:
        return int(float(s))
    except (TypeError, ValueError):
        return None


def _tier1_fxtwitter(tweet_id: str) -> HydratedPost | None:
    url = f"https://api.fxtwitter.com/status/{tweet_id}"
    try:
        resp = _transport(url, X_FXTWITTER_TIMEOUT_S)
        if resp.status_code != 200:
            return None
        data = resp.json()
    except Exception:  # noqa: BLE001
        return None
    tweet = data.get("tweet") if isinstance(data, dict) else None
    if not isinstance(tweet, dict):
        return None
    author = tweet.get("author") or {}
    return HydratedPost(
        tweet_id=tweet_id,
        text=tweet.get("text"),
        display_name=author.get("name"),
        screen_name=author.get("screen_name") or author.get("username"),
        avatar_url=author.get("avatar_url"),
        likes=_to_int(tweet.get("likes")),
        retweets=_to_int(tweet.get("retweets")),
        replies=_to_int(tweet.get("replies")),
        views=_to_int(tweet.get("views")),
        created_at=tweet.get("created_at"),
        tier=1,
    )


def _tier2_syndication(tweet_id: str) -> HydratedPost | None:
    token = syndication_token(tweet_id)
    url = (
        "https://cdn.syndication.twimg.com/tweet-result"
        f"?id={tweet_id}&token={token}"
    )
    try:
        resp = _transport(url, X_SYNDICATION_TIMEOUT_S)
        if resp.status_code != 200:
            return None
        data = resp.json()
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(data, dict) or not data.get("text"):
        return None
    user = data.get("user") or {}
    return HydratedPost(
        tweet_id=tweet_id,
        text=data.get("text"),
        display_name=user.get("name"),
        screen_name=user.get("screen_name"),
        avatar_url=user.get("profile_image_url_https"),
        likes=_to_int(data.get("favorite_count")),
        retweets=_to_int(data.get("conversation_count")),  # best available
        replies=_to_int(data.get("conversation_count")),
        views=_to_int(data.get("views")),
        created_at=data.get("created_at"),
        tier=2,
    )


def _tier3_oembed(tweet_id: str) -> HydratedPost | None:
    url = (
        "https://publish.twitter.com/oembed"
        f"?url=https://twitter.com/i/web/status/{tweet_id}"
    )
    try:
        resp = _transport(url, X_OEMBED_TIMEOUT_S)
        if resp.status_code != 200:
            return None
        data = resp.json()
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(data, dict):
        return None
    fragment = data.get("html") or ""
    text = _strip_html(fragment)
    if not text:
        return None
    return HydratedPost(
        tweet_id=tweet_id,
        text=text,
        display_name=data.get("author_name"),
        screen_name=None,
        tier=3,
    )


_TIERS: tuple[Callable[[str], HydratedPost | None], ...] = (
    _tier1_fxtwitter,
    _tier2_syndication,
    _tier3_oembed,
)


def hydrate_one(tweet_id: str, *, use_cache: bool = True) -> HydratedPost | None:
    """Run the 3-tier chain for one tweet. Returns None if every tier fails."""
    tid = str(tweet_id)
    store: Store | None = None
    if use_cache:
        try:
            store = get_store()
            cached = store.get_hydration(tid)
            if cached:
                return HydratedPost(**{k: cached.get(k) for k in (
                    "tweet_id", "text", "display_name", "screen_name", "avatar_url",
                    "likes", "retweets", "replies", "views", "created_at", "tier",
                )})
        except Exception:  # noqa: BLE001 — cache is best-effort
            store = None

    for tier_fn in _TIERS:
        post = tier_fn(tid)
        if post is not None and (post.text or post.display_name):
            if use_cache and store is not None:
                try:
                    store.set_hydration(tid, post.as_dict(), post.tier, X_HYDRATION_TTL_S)
                except Exception:  # noqa: BLE001
                    pass
            return post
    return None


def hydrate_batch(
    tweet_ids: list[str], *, use_cache: bool = True, pause_s: float | None = None
) -> dict[str, HydratedPost]:
    """Hydrate in batches of 5 with a pause between batches (ULTRA_PROMPT §3)."""
    pause = X_HYDRATION_BATCH_PAUSE_S if pause_s is None else pause_s
    out: dict[str, HydratedPost] = {}
    ids = [str(t) for t in tweet_ids if t]
    for i in range(0, len(ids), X_HYDRATION_BATCH):
        chunk = ids[i : i + X_HYDRATION_BATCH]
        for tid in chunk:
            post = hydrate_one(tid, use_cache=use_cache)
            if post is not None:
                out[tid] = post
        if i + X_HYDRATION_BATCH < len(ids) and pause > 0:
            time.sleep(pause)
    return out
