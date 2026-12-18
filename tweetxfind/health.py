"""Side-effect-free health doctor.

Rules (ULTRA_PROMPT §8.5): no network calls, no subprocesses, no auth
workflow triggers — static config, version strings, in-memory/store state only.
"""

from __future__ import annotations

import time
from typing import Any

from . import PRODUCT_NAME, __version__
from .channels import all_channels, registry_audit
from .circuit import breaker
from .config import (
    DEFAULT_CHANNELS,
    DEFAULT_DEPTH,
    DEFAULT_WINDOW,
    MAX_DEPTH,
    TIME_WINDOWS,
)
from .models import HealthReport

_START = time.time()


def health_report() -> HealthReport:
    channels = [ch.describe() for ch in all_channels()]
    problems = registry_audit()

    store_stats: dict[str, Any] = {}
    store_error: str | None = None
    try:
        from .store import get_store

        store_stats = get_store().stats()
    except Exception as exc:  # noqa: BLE001
        store_error = f"{type(exc).__name__}: {exc}"

    checks: list[dict[str, str]] = []

    audit_ok = not problems
    checks.append(
        {
            "name": "requires_key_audit",
            "status": "pass" if audit_ok else "fail",
            "detail": "all channels declare requires_key=None"
            if audit_ok
            else "; ".join(problems),
        }
    )

    all_null = all(c.get("requires_key") is None for c in channels)
    checks.append(
        {
            "name": "zero_key_policy",
            "status": "pass" if all_null else "fail",
            "detail": f"{len(channels)} channels registered",
        }
    )

    open_breakers = {k: v for k, v in breaker.snapshot().items() if v == "open"}
    checks.append(
        {
            "name": "circuit_breakers",
            "status": "pass" if not open_breakers else "warn",
            "detail": (
                "no open breakers"
                if not open_breakers
                else f"open: {', '.join(sorted(open_breakers))}"
            ),
        }
    )

    checks.append(
        {
            "name": "store",
            "status": "pass" if store_error is None else "warn",
            "detail": store_error or f"{store_stats.get('hydration_cached', 0)} cached hydrations",
        }
    )

    from .mounting.coordinator import coordinator

    coord = coordinator.status()
    coord_detail = "coordinator cold (will fetch on demand)"
    if coord:
        parts = ["{}({}s)".format(k, v["age_s"]) for k, v in coord.items()]
        coord_detail = "feeds: " + ", ".join(parts)
    checks.append(
        {
            "name": "feed_coordinator",
            "status": "pass" if coord else "warn",
            "detail": coord_detail,
        }
    )

    status = "ok" if all(c["status"] != "fail" for c in checks) else "degraded"

    return HealthReport(
        status=status,  # type: ignore[arg-type]
        version=__version__,
        product=PRODUCT_NAME,
        uptime_s=round(time.time() - _START, 1),
        requires_key=None,
        channels=channels,
        breakers=breaker.snapshot(),
        store=store_stats,
        config={
            "default_window": DEFAULT_WINDOW,
            "default_depth": DEFAULT_DEPTH,
            "max_depth": MAX_DEPTH,
            "windows": list(TIME_WINDOWS.keys()),
            "default_channels": list(DEFAULT_CHANNELS),
            "time_zone": "IST (UTC+05:30)",
        },
        checks=checks,
    )
