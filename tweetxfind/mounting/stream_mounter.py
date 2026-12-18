"""StreamMounter — infinite self-healing poll loop (Report 4, layer 4).

Never terminates unless running=False; on failure sleeps 1.5× the normal
delay; never busy-loops; warms up once and reuses the session.

In this architecture the Coordinator owns the poll loop for the two mounting
origins; StreamMounter is the generic per-feed worker used when a future
origin is added (it wraps StealthClient + adaptive delay from the prober).
"""

from __future__ import annotations

import asyncio
import logging
import random
from dataclasses import dataclass, field
from typing import Awaitable, Callable

from .behavioral_prober import ProbeResult, probe_origin
from .stealth_client import StealthClient

log = logging.getLogger(__name__)

FetchFn = Callable[[str], Awaitable[str | None]]


@dataclass
class StreamMounter:
    """One mounter per feed origin."""

    key: str
    url: str
    min_delay_s: float = 2.5
    max_delay_s: float = 5.0
    on_item: Callable[[str], None] | None = None
    running: bool = False
    probe: ProbeResult | None = None
    cycles: int = 0
    failures: int = 0
    last_ok_at: float | None = None
    _task: asyncio.Task | None = None
    _client: StealthClient | None = None
    _last_xml: str | None = field(default=None, repr=False)

    async def _ensure_client(self) -> StealthClient:
        if self._client is None:
            origin = "/".join(self.url.split("/")[:3])
            self._client = StealthClient(origin)
        return self._client

    def _delay(self) -> float:
        """Normal delay, biased by probe classification if available."""
        base = random.uniform(self.min_delay_s, self.max_delay_s)
        if self.probe is not None and self.probe.is_bot_protected:
            # 70% to the slow end (Report 4 adaptive rule)
            slow = self.min_delay_s + 0.7 * (self.max_delay_s - self.min_delay_s)
            base = slow if random.random() < 0.7 else base
        return base

    async def cycle(self) -> str | None:
        """One poll cycle: fetch, hand to callback, return XML (or None)."""
        client = await self._ensure_client()
        xml = await client.get_feed(self.url)
        if xml:
            self.cycles += 1
            import time as _time

            self.last_ok_at = _time.time()
            self._last_xml = xml
            if self.on_item is not None:
                try:
                    self.on_item(xml)
                except Exception as exc:  # noqa: BLE001
                    log.warning("mounter %s callback error: %s", self.key, exc)
            return xml
        self.failures += 1
        return None

    async def _loop(self) -> None:
        # One-shot probe at startup (detection only).
        try:
            origin = "/".join(self.url.split("/")[:3])
            self.probe = await probe_origin(origin)
        except Exception as exc:  # noqa: BLE001
            log.debug("mounter %s probe failed: %s", self.key, exc)

        await self._ensure_client()
        assert self._client is not None
        await self._client.warm_up()

        self.running = True
        while self.running:
            try:
                await self.cycle()
                await asyncio.sleep(self._delay())
            except asyncio.CancelledError:
                break
            except Exception as exc:  # noqa: BLE001 — self-healing
                self.failures += 1
                log.warning("mounter %s cycle error: %s", self.key, exc)
                # 1.5× backoff on failure; never busy-loop
                await asyncio.sleep(self._delay() * 1.5)

    def start(self) -> None:
        if self._task is None or self._task.done():
            try:
                loop = asyncio.get_running_loop()
            except RuntimeError:
                log.debug("mounter.start() outside loop — deferred")
                return
            self._task = loop.create_task(self._loop())

    async def stop(self) -> None:
        self.running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
            self._task = None
        if self._client is not None:
            await self._client.close()
            self._client = None

    def status(self) -> dict:
        return {
            "key": self.key,
            "running": self.running,
            "cycles": self.cycles,
            "failures": self.failures,
            "last_ok_at": self.last_ok_at,
            "bot_protected": self.probe.is_bot_protected if self.probe else None,
            "adaptive_delay_s": self.probe.adaptive_delay_s if self.probe else None,
        }
