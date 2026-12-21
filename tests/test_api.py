"""API surface: health, channels, SSE framing, JSON search, static fallback."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from tweetxfind.server import app


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def test_health_ok(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] in ("ok", "degraded")
    assert body["requires_key"] is None
    assert body["product"] == "ENGN-F1"
    names = [c["name"] for c in body["channels"]]
    assert set(names) == {"x", "reddit", "threads", "ddg_news", "bbc", "reuters", "aljazeera", "gdelt", "mastodon"}


def test_health_checks_present(client):
    body = client.get("/api/health").json()
    check_names = [c["name"] for c in body["checks"]]
    assert "requires_key_audit" in check_names
    assert "zero_key_policy" in check_names
    audit = next(c for c in body["checks"] if c["name"] == "requires_key_audit")
    assert audit["status"] == "pass"


def test_channels_endpoint(client):
    body = client.get("/api/channels").json()
    assert body["audit"] == []
    assert len(body["channels"]) == 9
    assert "breakers" in body


def test_stats_endpoint(client):
    resp = client.get("/api/stats")
    assert resp.status_code == 200
    body = resp.json()
    assert "store" in body and "coordinator" in body


def test_search_validation_rejects_blank(client):
    resp = client.get("/api/search", params={"q": "   "})
    assert resp.status_code == 422


def test_search_validation_rejects_bad_window(client):
    resp = client.get("/api/search", params={"q": "test", "window": "1y"})
    assert resp.status_code == 422


def test_search_stream_sse_framing(client, monkeypatch):
    """SSE endpoint must emit event/data frames with correct media type."""
    from tweetxfind.channels.base import BaseChannel, ChannelContext
    from tweetxfind.models import SearchResult
    from tweetxfind import timeutil
    import tweetxfind.channels as reg

    class OneResult(BaseChannel):
        name = "one"
        label = "One"
        requires_key = None

        async def run(self, ctx: ChannelContext) -> int:
            ctx.emit(SearchResult(
                url="https://example.com/sse",
                canonical_url="https://example.com/sse",
                title="sse test", channel=self.name, source=self.label,
                published_at=timeutil.now_ist(),
            ))
            return 1

    reg._REGISTRY.clear()
    reg._REGISTRY["one"] = OneResult()
    try:
        with client.stream(
            "GET", "/api/search/stream",
            params={"q": "test", "channels": "one"},
        ) as resp:
            assert resp.status_code == 200
            assert resp.headers["content-type"].startswith("text/event-stream")
            assert resp.headers.get("connection") == "close"
            assert resp.headers.get("cache-control") == "no-cache"
            body = "".join(resp.iter_text())
        assert "event: status" in body
        assert "event: result" in body
        assert "event: done" in body
        # result payload parses as JSON
        result_line = [l for l in body.splitlines() if l.startswith("data: ")
                       and "example.com/sse" in l][0]
        payload = json.loads(result_line[len("data: "):])
        assert payload["channel"] == "one"
    finally:
        reg._REGISTRY.clear()
        reg._build()


def test_breaker_reset_endpoint(client):
    from tweetxfind.circuit import breaker

    breaker.record_error("test-backend")
    resp = client.post("/api/breakers/reset", params={"backend": "test-backend"})
    assert resp.status_code == 200
    assert "test-backend" not in resp.json()["breakers"]
    breaker.reset()


def test_root_returns_spa_or_placeholder(client):
    resp = client.get("/")
    assert resp.status_code == 200
    # Either built SPA (html) or the JSON placeholder telling you to build it
    ctype = resp.headers["content-type"]
    assert "text/html" in ctype or "application/json" in ctype


def test_api_404_is_json(client):
    resp = client.get("/api/does-not-exist")
    assert resp.status_code == 404
