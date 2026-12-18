"""Pydantic models: search requests, results, and SSE event envelopes."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

Severity = Literal["SEVERE", "CRITICAL", "WARNING", "INFO"]
Relevance = Literal["high", "possible", "low"]


class Engagement(BaseModel):
    """Hydrated X engagement metrics (all optional — not every tier yields all)."""

    likes: int | None = None
    retweets: int | None = None
    replies: int | None = None
    views: int | None = None


class Author(BaseModel):
    display_name: str | None = None
    screen_name: str | None = None
    avatar_url: str | None = None


class SearchResult(BaseModel):
    """One card in the stream — discovery metadata plus optional hydration."""

    url: str
    canonical_url: str
    title: str = ""
    snippet: str = ""
    channel: str
    source: str = ""                     # human label e.g. "X/Twitter", "BBC"
    published_at: datetime | None = None # aware, IST-normalised on serialisation
    published_raw: str | None = None
    severity: Severity = "INFO"
    relevance: Relevance = "low"
    relevance_score: float = 0.0
    hydrated: bool = False
    tweet_id: str | None = None
    author: Author | None = None
    engagement: Engagement | None = None
    text: str | None = None              # full hydrated text when available
    engine: str | None = None            # which discovery engine produced it
    fetched_at: datetime = Field(default_factory=datetime.utcnow)

    @field_validator("url", "canonical_url")
    @classmethod
    def _http_only(cls, v: str) -> str:
        if not v.startswith(("http://", "https://")):
            raise ValueError("only http(s) URLs are allowed in results")
        return v


class SearchRequest(BaseModel):
    q: str = Field(min_length=1, max_length=512)
    window: Literal["24h", "48h", "72h", "7d", "10d", "30d", "any"] = "24h"
    depth: int = Field(default=50, ge=1, le=150)
    channels: tuple[str, ...] | None = None  # None = all registered

    @field_validator("q")
    @classmethod
    def _strip_q(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("query must not be blank")
        return v


class ChannelStatus(BaseModel):
    channel: str
    state: Literal["started", "done", "error", "breaker_open"]
    detail: str | None = None
    count: int = 0


class StreamDone(BaseModel):
    total: int
    counts: dict[str, int]
    elapsed_ms: int
    breakers: dict[str, str]
    dropped_out_of_window: int = 0
    hydrated: int = 0
    buckets: dict[str, int] = Field(default_factory=dict)


class HealthReport(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    product: str
    uptime_s: float
    requires_key: None = None            # policy: always null
    channels: list[dict[str, Any]]
    breakers: dict[str, str]
    store: dict[str, Any]
    config: dict[str, Any]
    checks: list[dict[str, str]] = Field(default_factory=list)
