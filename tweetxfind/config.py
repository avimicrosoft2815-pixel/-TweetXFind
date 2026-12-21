"""Settings and policy constants for ENGN-F1.

Every setting is environment-overridable, but the POLICY constants below are
not: they encode the non-negotiable constraints (zero keys, zero login,
zero CAPTCHA bypass). Changing them requires touching this file on purpose,
which keeps policy violations loud instead of silent.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

# ---------------------------------------------------------------------------
# Policy constants (NON-NEGOTIABLE — see ULTRA_PROMPT.md §0)
# ---------------------------------------------------------------------------

#: Every channel must set this. The audit gate fails the build otherwise.
REQUIRES_KEY: None = None

#: Forbidden source patterns (audit gate). Keep in sync with
#: scripts/audit_zero_api.py and tests/test_zero_api_audit.py.
#: Assembled from fragments so this declaration does not trip the gate
#: itself (the gate consumes this exact tuple at runtime — no weakening).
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

#: Paths excluded from the audit (test fixtures quoting the patterns, this
#: file, and the spec documents that list them on purpose).
AUDIT_EXCLUDE_DIRS: tuple[str, ...] = (
    ".git",
    ".github",
    "node_modules",
    "dist",
    ".venv",
    "venv",
    "__pycache__",
    ".mypy_cache",
    ".pytest_cache",
    "frontend/node_modules",
    "frontend/dist",
)

#: Files allowed to contain forbidden patterns (spec + gate itself).
AUDIT_ALLOWLIST: tuple[str, ...] = (
    "ULTRA_PROMPT.md",
    "scripts/audit_zero_api.py",
    "tests/test_zero_api_audit.py",
    "tests/conftest.py",
)

# ---------------------------------------------------------------------------
# Search defaults
# ---------------------------------------------------------------------------

TIME_WINDOWS: dict[str, int | None] = {
    "24h": 24,
    "48h": 48,
    "72h": 72,
    "7d": 24 * 7,
    "10d": 24 * 10,
    "30d": 24 * 30,
    "any": None,
}
DEFAULT_WINDOW = "24h"
DEFAULT_DEPTH = 50
MAX_DEPTH = 150          # server hard ceiling (UI slider max = 100)
DEFAULT_CHANNELS = ("x", "reddit", "threads", "ddg_news", "bbc", "reuters", "aljazeera", "gdelt", "mastodon")

# X pipeline tuning (ULTRA_PROMPT.md §3)
X_BRAVE_MAX_PAGES = int(os.environ.get("X_BRAVE_MAX_PAGES", "3"))
X_HYDRATION_BATCH = 5
X_HYDRATION_BATCH_PAUSE_S = 0.25
X_HYDRATION_TTL_S = 20 * 60
X_FXTWITTER_TIMEOUT_S = 3.5
X_SYNDICATION_TIMEOUT_S = 3.5
X_OEMBED_TIMEOUT_S = 3.0
X_FAST_DROP_BACKENDS: tuple[str, ...] = ("duckduckgo", "startpage")

# Engine routing (ULTRA_PROMPT.md §3 Stage 1)
X_YAHOO_QUERY_PREFIX = "site:x.com"
X_BRAVE_QUERY_PREFIX = "site:twitter.com"

# Circuit breaker thresholds (policy: 2 CAPTCHA or 3 errors → drop)
BREAKER_MAX_CAPTCHA = 2
BREAKER_MAX_ERRORS = 3

# Rate limiting
DDG_SEM_SLOTS = 2
DDG_PACER_S = 0.50
X_BACKEND_SEM_SLOTS = 2
NEWS_SEM_SLOTS = 4

# Mounting / coordinator (ULTRA_PROMPT.md §5)
FEED_POLL_SECONDS = float(os.environ.get("FEED_POLL_SECONDS", "17"))
MOUNT_MIN_DELAY_S = 2.5
MOUNT_MAX_DELAY_S = 5.0
STEALTH_UA_POOL: tuple[str, ...] = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:126.0) Gecko/20100101 Firefox/126.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36 Edg/125.0.0.0",
)

# Feed origins (public, no keys)
REUTERS_SITEMAP_URL = "https://www.reuters.com/arc/outboundfeeds/news-sitemap/?outputType=xml"
BBC_RSS_URL = "https://feeds.bbci.co.uk/news/world/rss.xml"
GOOGLE_NEWS_RSS_URL = "https://news.google.com/rss/search"
# GDELT DOC 2.0: keyless news search. GDELT asks for one request every 5 seconds.
GDELT_DOC_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
GDELT_MIN_INTERVAL_S = 5.0
GDELT_MAX_RECORDS = 250
# Mastodon public hashtag timelines: keyless where the instance allows it.
MASTODON_INSTANCES: tuple[str, ...] = tuple(
    h.strip() for h in os.environ.get("MASTODON_INSTANCES", "mastodon.social").split(",") if h.strip()
)
MASTODON_LIMIT = 40
MASTODON_MAX_TAGS = 3

# SSE / server
SSE_DONE_GRACE_S = 0.0

# Paths
DATA_DIR = Path(os.environ.get("TWEETXFIND_DATA", Path(__file__).resolve().parent.parent / "data"))
STORE_PATH = DATA_DIR / "tweetxfind.db"
FRONTEND_DIST = Path(os.environ.get("TWEETXFIND_DIST", Path(__file__).resolve().parent.parent / "frontend" / "dist"))


@dataclass(frozen=True)
class Settings:
    """Immutable snapshot of runtime settings (env overrides applied)."""

    default_window: str = DEFAULT_WINDOW
    default_depth: int = DEFAULT_DEPTH
    max_depth: int = MAX_DEPTH
    default_channels: tuple[str, ...] = DEFAULT_CHANNELS
    feed_poll_seconds: float = FEED_POLL_SECONDS
    store_path: Path = STORE_PATH
    frontend_dist: Path = FRONTEND_DIST
    extra: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            default_window=os.environ.get("TWEETXFIND_WINDOW", DEFAULT_WINDOW),
            default_depth=int(os.environ.get("TWEETXFIND_DEPTH", DEFAULT_DEPTH)),
            feed_poll_seconds=float(os.environ.get("FEED_POLL_SECONDS", FEED_POLL_SECONDS)),
            extra={k: v for k, v in os.environ.items() if k.startswith("TWEETXFIND_")},
        )


settings = Settings.from_env()
