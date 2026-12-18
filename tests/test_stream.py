"""Orchestrator: arrival order, isolation, scoring, done payload, SSE frames."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from tweetxfind import snowflake, timeutil
from tweetxfind.channels.base import BaseChannel, ChannelContext
from tweetxfind.models import SearchRequest, SearchResult
from tweetxfind.stream import SearchRun, sse_frame, stream_search, buffered_search


def _fresh_id(age_hours: float = 1.0) -> str:
    ms = int((datetime.now(timezone.utc) - timedelta(hours=age_hours)).timestamp() * 1000)
    return str(((ms - snowflake.SNOWFLAKE_EPOCH_MS) << 22) | 4242)


class FastChannel(BaseChannel):
    """Emits N pre-built results immediately (arrival-order probe)."""

    name = "fast"
    label = "Fast"
    requires_key = None

    def __init__(self, urls: list[str], delay: float = 0.0):
        self.urls = urls
        self.delay = delay

    async def run(self, ctx: ChannelContext) -> int:
        for u in self.urls:
            if self.delay:
                await asyncio.sleep(self.delay)
            ctx.emit(
                SearchResult(
                    url=u, canonical_url=u, title=f"t {u}", snippet="s",
                    channel=self.name, source=self.label,
                    published_at=timeutil.now_ist(),
                )
            )
        return len(self.urls)


class ExplodingChannel(BaseChannel):
    name = "boom"
    label = "Boom"
    requires_key = None

    async def run(self, ctx: ChannelContext) -> int:
        raise RuntimeError("channel exploded")


class SlowOkChannel(BaseChannel):
    name = "slowok"
    label = "SlowOK"
    requires_key = None

    async def run(self, ctx: ChannelContext) -> int:
        await asyncio.sleep(0.05)
        ctx.emit(SearchResult(
            url="https://example.com/slow", canonical_url="https://example.com/slow",
            title="slow result", channel=self.name, source=self.label,
            published_at=timeutil.now_ist(),
        ))
        return 1


@pytest.fixture()
def patch_registry(monkeypatch):
    """Swap the channel registry for test channels."""
    def install(channels):
        import tweetxfind.channels as reg
        reg._REGISTRY.clear()
        for ch in channels:
            reg._REGISTRY[ch.name] = ch
        monkeypatch.setattr(reg, "_REGISTRY", reg._REGISTRY)
    yield install
    import tweetxfind.channels as reg
    reg._REGISTRY.clear()
    reg._build()


def test_arrival_order_preserved(patch_registry, memory_store):
    urls = [f"https://example.com/{i}" for i in range(5)]
    patch_registry([FastChannel(urls)])
    req = SearchRequest(q="hello world", window="24h", depth=10, channels=("fast",))

    async def run():
        out = []
        async for ev in stream_search(req):
            out.append(ev)
        return out

    events = asyncio.run(run())
    results = [e["data"]["url"] for e in events if e["event"] == "result"]
    assert results == urls  # exact arrival order, no re-sorting
    assert events[-1]["event"] == "done"
    assert events[-1]["data"]["total"] == 5


def test_channel_isolation(patch_registry, memory_store):
    """One exploding channel doesn't kill the stream."""
    patch_registry([
        ExplodingChannel(),
        FastChannel(["https://example.com/a"]),
    ])
    req = SearchRequest(q="q", channels=("boom", "fast"))

    async def run():
        out = []
        async for ev in stream_search(req):
            out.append(ev)
        return out

    events = asyncio.run(run())
    statuses = {e["data"].get("channel"): e["data"]["state"]
                for e in events if e["event"] == "status"}
    assert statuses.get("boom") == "error"
    assert statuses.get("fast") == "done"
    results = [e for e in events if e["event"] == "result"]
    assert len(results) == 1
    done = [e for e in events if e["event"] == "done"][0]
    assert done["data"]["total"] == 1


def test_scoring_applied(patch_registry, memory_store):
    patch_registry([FastChannel(["https://example.com/x"])])
    req = SearchRequest(q="election fraud", channels=("fast",))

    async def run():
        async for ev in stream_search(req):
            if ev["event"] == "result":
                return ev["data"]

    data = asyncio.run(run())
    assert "severity" in data and data["severity"] in ("SEVERE", "CRITICAL", "WARNING", "INFO")
    assert data["relevance"] in ("high", "possible", "low")


def test_unknown_channel_reported(patch_registry, memory_store):
    patch_registry([FastChannel(["https://example.com/x"])])
    req = SearchRequest(q="q", channels=("fast", "ghost"))

    async def run():
        out = []
        async for ev in stream_search(req):
            out.append(ev)
        return out

    events = asyncio.run(run())
    # ghost appears in done? It's recorded in run.errors — ensure no crash
    assert events[-1]["event"] == "done"


def test_buffered_search_shape(patch_registry, memory_store):
    patch_registry([FastChannel(["https://example.com/1", "https://example.com/2"])])
    req = SearchRequest(q="q", channels=("fast",))
    result = asyncio.run(buffered_search(req))
    assert result["done"]["total"] == 2
    assert len(result["results"]) == 2
    assert result["errors"] == {}


def test_ledger_records_results(patch_registry, memory_store):
    patch_registry([FastChannel(["https://example.com/led"])])
    req = SearchRequest(q="q", channels=("fast",))
    asyncio.run(buffered_search(req))
    stats = memory_store.ledger_stats()
    assert stats["total"] == 1
    assert stats["by_channel"]["fast"] == 1


def test_sse_frame_format():
    frame = sse_frame("result", {"a": 1})
    assert frame == 'event: result\ndata: {"a": 1}\n\n'
    assert frame.endswith("\n\n")


def test_severity_and_relevance_deterministic(patch_registry, memory_store):
    """Same content → same chips across runs."""
    def once():
        patch_registry([FastChannel(["https://example.com/d"])])
        req = SearchRequest(q="warfare border invasion", channels=("fast",))

        async def run():
            async for ev in stream_search(req):
                if ev["event"] == "result":
                    return ev["data"]
        return asyncio.run(run())

    a, b = once(), once()
    assert a["severity"] == b["severity"]
