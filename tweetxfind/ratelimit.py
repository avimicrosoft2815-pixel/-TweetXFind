"""Named asyncio semaphores + pacers — per-backend isolation everywhere.

Rule from the briefing: a slow engine must never block a healthy one, and
cross-channel DDG bursts must be paced so we never trip upstream buckets.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field

from .config import (
    DDG_PACER_S,
    DDG_SEM_SLOTS,
    NEWS_SEM_SLOTS,
    X_BACKEND_SEM_SLOTS,
)


@dataclass
class SemaphoreRegistry:
    """Create-once named semaphores (event-loop bound after first use)."""

    _sems: dict[str, asyncio.Semaphore] = field(default_factory=dict)
    _sizes: dict[str, int] = field(default_factory=dict)
    _lock: asyncio.Lock | None = None

    def get(self, name: str, slots: int) -> asyncio.Semaphore:
        sem = self._sems.get(name)
        if sem is None:
            sem = asyncio.Semaphore(slots)
            self._sems[name] = sem
            self._sizes[name] = slots
        return sem

    def sizes(self) -> dict[str, int]:
        return dict(self._sizes)


@dataclass
class Pacer:
    """Minimum interval between acquisitions (monotonic clock)."""

    interval_s: float
    _last: float = 0.0
    _lock: asyncio.Lock | None = field(default=None, repr=False)

    async def wait(self) -> None:
        if self.interval_s <= 0:
            return
        if self._lock is None:
            self._lock = asyncio.Lock()
        async with self._lock:
            now = time.monotonic()
            delay = self._last + self.interval_s - now
            if delay > 0:
                await asyncio.sleep(delay)
            self._last = time.monotonic()


# Process-wide registries (channels import these).
sems = SemaphoreRegistry()

# Well-known slots (ULTRA_PROMPT.md §3 / §5)
DDG_PACER = Pacer(DDG_PACER_S)
NEWS_PACER = Pacer(0.20)


def x_backend_sem(engine: str) -> asyncio.Semaphore:
    """Isolated semaphore per X discovery engine."""
    return sems.get(f"x:{engine}", X_BACKEND_SEM_SLOTS)


def ddg_sem() -> asyncio.Semaphore:
    """Shared DDG-family semaphore (news + social non-X channels)."""
    return sems.get("ddg:shared", DDG_SEM_SLOTS)


def news_sem() -> asyncio.Semaphore:
    return sems.get("news", NEWS_SEM_SLOTS)


def x_channel_sem() -> asyncio.Semaphore:
    """Whole-X-channel isolation from other channels."""
    return sems.get("x:channel", X_BACKEND_SEM_SLOTS + 2)
