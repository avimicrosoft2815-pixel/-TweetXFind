"""Search orchestrator: parallel channels → arrival-order queue → SSE events.

Contract (ULTRA_PROMPT §1.4 / §6):
  * one asyncio task per channel, results pushed into a shared queue the
    moment they pass filtering — arrival order is sacred, never re-sorted;
  * one channel's failure → `status: error` event, stream continues;
  * every result gets severity + BM25 before emission;
  * the ledger records every observed result (continuity layer).
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from datetime import datetime
from typing import Any, AsyncIterator

from . import timeutil
from .bm25 import BM25Scorer
from .circuit import breaker
from .channels import all_channels, channel_by_name, registry_audit
from .channels.base import ChannelContext
from .config import MAX_DEPTH
from .models import SearchResult, SearchRequest, StreamDone
from .query import understand_query
from .severity import assess_severity
from .store import get_store

log = logging.getLogger(__name__)

# Internal queue signals
_DONE = object()


class SearchRun:
    """One search invocation: channels in parallel, arrival-order output."""

    def __init__(self, req: SearchRequest) -> None:
        self.req = req
        self.plan = understand_query(req.q)
        self.now_ist = timeutil.now_ist()
        self.scorer = BM25Scorer()
        self.results: list[SearchResult] = []
        self.counts: dict[str, int] = {}
        self.errors: dict[str, str] = {}
        self.started = time.monotonic()
        self.dropped_out_of_window = 0
        self.hydrated_count = 0
        self._queue: asyncio.Queue[Any] = asyncio.Queue()
        self._search_id: int | None = None

    # -- channel selection -------------------------------------------------

    def _selected_channels(self):
        names = self.req.channels
        if not names:
            return all_channels()
        chosen = []
        for n in names:
            ch = channel_by_name(n)
            if ch is None:
                self.errors[n] = "unknown channel"
                continue
            chosen.append(ch)
        return chosen

    # -- emission (called from channel tasks) -------------------------------

    def _emit(self, result: SearchResult) -> None:
        """Score, classify, ledger, and enqueue one result (arrival order)."""
        # Severity: single-source by default (each result is one source).
        doc_text = " ".join(
            t for t in (result.title, result.snippet, result.text) if t
        )
        verdict = assess_severity(doc_text, single_source=True)
        result.severity = verdict.level  # type: ignore[assignment]

        score = self.scorer.score_and_add(doc_text, self.plan.core_tokens)
        result.relevance_score = round(score, 3)
        result.relevance = self.scorer.tier(score)  # type: ignore[assignment]

        if result.channel not in self.counts:
            self.counts[result.channel] = 0
        self.counts[result.channel] += 1
        if result.hydrated:
            self.hydrated_count += 1
        self.results.append(result)

        try:
            get_store().record_result(
                url=result.canonical_url,
                channel=result.channel,
                tweet_id=result.tweet_id,
                title=result.title,
                severity=result.severity,
            )
        except Exception as exc:  # noqa: BLE001 — ledger is best-effort
            log.debug("ledger write failed: %s", exc)

        self._queue.put_nowait(("result", result))

    # -- execution ----------------------------------------------------------

    async def _run_channel(self, ch) -> None:
        name = ch.name
        if not breaker.allow(f"text:{name}") and name == "x":
            pass  # X engines have their own keys; channel-level check below
        self._queue.put_nowait(("status", {"channel": name, "state": "started"}))
        ctx = ChannelContext(
            plan=self.plan,
            window=self.req.window,
            depth=min(self.req.depth, MAX_DEPTH),
            now_ist=self.now_ist,
            emit=self._emit,
        )
        try:
            count = await asyncio.wait_for(ch.run(ctx), timeout=90.0)
            self._queue.put_nowait(
                ("status", {"channel": name, "state": "done", "count": count})
            )
        except asyncio.TimeoutError:
            self.errors[name] = "timeout"
            self._queue.put_nowait(
                ("status", {"channel": name, "state": "error", "detail": "timeout"})
            )
        except asyncio.CancelledError:
            self._queue.put_nowait(
                ("status", {"channel": name, "state": "error", "detail": "cancelled"})
            )
            raise
        except Exception as exc:  # noqa: BLE001 — isolation guarantee
            log.exception("channel %s failed", name)
            self.errors[name] = f"{type(exc).__name__}: {str(exc)[:160]}"
            self._queue.put_nowait(
                (
                    "status",
                    {"channel": name, "state": "error", "detail": self.errors[name]},
                )
            )

    async def _supervise(self) -> None:
        channels = self._selected_channels()
        if not channels:
            self._queue.put_nowait(_DONE)
            return
        tasks = [asyncio.create_task(self._run_channel(ch)) for ch in channels]
        try:
            await asyncio.gather(*tasks, return_exceptions=True)
        finally:
            self._queue.put_nowait(_DONE)

    # -- event iteration ----------------------------------------------------

    async def events(self) -> AsyncIterator[dict[str, Any]]:
        """Yield event dicts in arrival order until all channels finish."""
        problems = registry_audit()
        if problems:
            yield {
                "event": "error",
                "data": {"error": "registry audit failed: " + "; ".join(problems)},
            }
            return

        try:
            self._search_id = get_store().begin_search(
                self.req.q, self.req.window, self.req.depth
            )
        except Exception as exc:  # noqa: BLE001
            log.debug("begin_search failed: %s", exc)

        supervisor = asyncio.create_task(self._supervise())
        try:
            while True:
                item = await self._queue.get()
                if item is _DONE:
                    break
                kind, payload = item
                if kind == "result":
                    yield {
                        "event": "result",
                        "data": json.loads(payload.model_dump_json()),
                    }
                elif kind == "status":
                    yield {"event": "status", "data": payload}
        finally:
            if not supervisor.done():
                supervisor.cancel()
                try:
                    await supervisor
                except (asyncio.CancelledError, Exception):  # noqa: BLE001
                    pass

        done = self._done_payload()
        try:
            if self._search_id is not None:
                get_store().finish_search(self._search_id, done.total)
        except Exception as exc:  # noqa: BLE001
            log.debug("finish_search failed: %s", exc)
        yield {"event": "done", "data": json.loads(done.model_dump_json())}

    def _done_payload(self) -> StreamDone:
        elapsed_ms = int((time.monotonic() - self.started) * 1000)
        return StreamDone(
            total=len(self.results),
            counts=dict(self.counts),
            elapsed_ms=elapsed_ms,
            breakers=breaker.snapshot(),
            dropped_out_of_window=self.dropped_out_of_window,
            hydrated=self.hydrated_count,
            buckets=self._bucket_counts(),
        )

    def _bucket_counts(self) -> dict[str, int]:
        from .timeutil import age_bucket

        out: dict[str, int] = {}
        for r in self.results:
            label = age_bucket(r.published_at)
            out[label] = out.get(label, 0) + 1
        return out

    # -- buffered (JSON API) ------------------------------------------------

    async def collect(self) -> dict[str, Any]:
        """Run to completion and return a JSON-serialisable summary."""
        async for _ in self.events():
            pass
        done = self._done_payload()
        return {
            "query": self.req.q,
            "window": self.req.window,
            "depth": self.req.depth,
            "results": [json.loads(r.model_dump_json()) for r in self.results],
            "done": json.loads(done.model_dump_json()),
            "errors": dict(self.errors),
        }


async def stream_search(req: SearchRequest) -> AsyncIterator[dict[str, Any]]:
    """Top-level SSE event iterator for one request."""
    run = SearchRun(req)
    async for event in run.events():
        yield event


async def buffered_search(req: SearchRequest) -> dict[str, Any]:
    """JSON API entry point."""
    run = SearchRun(req)
    return await run.collect()


def sse_frame(event: str, data: dict[str, Any]) -> str:
    """Format one SSE frame (single-line JSON data)."""
    payload = json.dumps(data, ensure_ascii=False, default=str)
    return f"event: {event}\ndata: {payload}\n\n"


async def sse_response(req: SearchRequest) -> AsyncIterator[str]:
    """Yield SSE-formatted strings for StreamingResponse."""
    try:
        async for ev in stream_search(req):
            yield sse_frame(ev["event"], ev["data"])
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001 — never break the wire mid-stream
        log.exception("stream failure")
        yield sse_frame("error", {"error": f"{type(exc).__name__}: {str(exc)[:200]}"})
    finally:
        # `Connection: close` is set by the route header; this newline pair
        # guarantees clients see a clean EOF (historical hang bug fix).
        yield ": bye\n\n"
