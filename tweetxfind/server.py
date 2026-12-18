"""FastAPI application: SSE search stream, JSON API, health, static SPA.

SSE discipline (from the briefing's cross-cutting fixes):
  * `Connection: close` + `Cache-Control: no-cache` + `X-Accel-Buffering: no`
    on every stream response — the historical hang bug stays fixed;
  * client disconnect cancels channel tasks cleanly.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import PRODUCT_NAME, __version__
from .config import DEFAULT_CHANNELS, DEFAULT_WINDOW, MAX_DEPTH, settings
from .health import health_report
from .models import SearchRequest
from .stream import sse_response

log = logging.getLogger(__name__)

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "close",
    "X-Accel-Buffering": "no",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start the coordinator feed cache (Solution C) — best-effort; it defers
    # itself gracefully when no loop is available at import time.
    from .mounting.coordinator import coordinator

    coordinator.start()
    log.info("%s %s up (coordinator polling=%ss)", PRODUCT_NAME, __version__,
             coordinator.poll_seconds)
    try:
        yield
    finally:
        await coordinator.stop()


app = FastAPI(
    title=PRODUCT_NAME,
    version=__version__,
    description=(
        "Zero-API-key, zero-login open-web keyword search. "
        "keyword-to-search discovery + keyword-to-context hydration."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


def _parse_request(
    q: str,
    window: str,
    depth: int,
    channels: str | None,
) -> SearchRequest:
    chans: tuple[str, ...] | None = None
    if channels:
        chans = tuple(c.strip() for c in channels.split(",") if c.strip())
    return SearchRequest(q=q, window=window, depth=depth, channels=chans)  # type: ignore[arg-type]


@app.get("/api/search/stream")
async def search_stream(
    request: Request,
    q: str = Query(min_length=1, max_length=512),
    window: str = Query(default=DEFAULT_WINDOW),
    depth: int = Query(default=50, ge=1, le=MAX_DEPTH),
    channels: str | None = Query(default=None),
):
    """SSE stream: status* → result* → done (arrival order)."""
    try:
        req = _parse_request(q, window, depth, channels)
    except Exception as exc:  # noqa: BLE001 — validation
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    async def gen():
        try:
            async for frame in sse_response(req):
                # Stop pushing if the client vanished (cancels cleanly upstream
                # when the generator is closed by the server).
                yield frame
        except asyncio.CancelledError:
            raise

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers=dict(SSE_HEADERS),
    )


@app.get("/api/search")
async def search_json(
    q: str = Query(min_length=1, max_length=512),
    window: str = Query(default=DEFAULT_WINDOW),
    depth: int = Query(default=50, ge=1, le=MAX_DEPTH),
    channels: str | None = Query(default=None),
):
    """Buffered JSON search (same pipeline, no streaming)."""
    try:
        req = _parse_request(q, window, depth, channels)
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(status_code=422, content={"detail": str(exc)})
    from .stream import buffered_search

    result = await buffered_search(req)
    return JSONResponse(content=result)


@app.get("/api/health")
async def health():
    """Side-effect-free doctor (no network, no subprocesses)."""
    return JSONResponse(content=health_report().model_dump(mode="json"))


@app.get("/api/channels")
async def channels():
    from .channels import all_channels, registry_audit
    from .circuit import breaker

    return JSONResponse(
        content={
            "channels": [ch.describe() for ch in all_channels()],
            "breakers": breaker.detail(),
            "audit": registry_audit(),
        }
    )


@app.get("/api/stats")
async def stats():
    from .mounting.coordinator import coordinator
    from .store import get_store

    return JSONResponse(
        content={
            "store": get_store().stats(),
            "coordinator": coordinator.status(),
        }
    )


@app.post("/api/breakers/reset")
async def reset_breakers(backend: str | None = None):
    """Ops recovery: close one breaker or all (explicit manual action)."""
    from .circuit import breaker

    breaker.reset(backend)
    return JSONResponse(content={"breakers": breaker.snapshot()})


# ---------------------------------------------------------------------------
# Static SPA
# ---------------------------------------------------------------------------

_dist = Path(settings.frontend_dist)
if _dist.is_dir():
    app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/")
    async def index():
        return FileResponse(_dist / "index.html")

    @app.get("/{full_path:path}")
    async def spa(full_path: str):
        # SPA fallback for non-API paths; API 404s stay JSON.
        if full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"detail": "not found"})
        candidate = _dist / full_path
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(_dist / "index.html")
else:
    @app.get("/")
    async def index_placeholder():
        return JSONResponse(
            content={
                "product": PRODUCT_NAME,
                "version": __version__,
                "message": "Frontend not built. Run `make build` (cd frontend && npm run build).",
                "health": "/api/health",
            }
        )
