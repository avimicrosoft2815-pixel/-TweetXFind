"""Rate limiter: named semaphores + pacer timing."""

from __future__ import annotations

import asyncio
import time

import pytest

from tweetxfind.ratelimit import Pacer, SemaphoreRegistry, ddg_sem, x_backend_sem


def test_registry_reuses_same_semaphore():
    reg = SemaphoreRegistry()
    a = reg.get("k", 2)
    b = reg.get("k", 5)
    assert a is b
    assert reg.sizes()["k"] == 2  # first size wins


@pytest.mark.asyncio
async def test_semaphore_limits_concurrency():
    reg = SemaphoreRegistry()
    sem = reg.get("s", 2)
    active = 0
    peak = 0

    async def worker():
        nonlocal active, peak
        async with sem:
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(0.02)
            active -= 1

    await asyncio.gather(*[worker() for _ in range(6)])
    assert peak <= 2


@pytest.mark.asyncio
async def test_pacer_enforces_interval():
    p = Pacer(0.05)
    t0 = time.monotonic()
    await p.wait()
    await p.wait()
    await p.wait()
    elapsed = time.monotonic() - t0
    # first call is free; next two cost >= 0.05 each
    assert elapsed >= 0.09


def test_wellknown_slots():
    assert ddg_sem() is ddg_sem()
    assert x_backend_sem("yahoo") is x_backend_sem("yahoo")
    assert x_backend_sem("yahoo") is not x_backend_sem("brave")
