"""BehavioralProber — one-shot startup probe of an origin (Report 4, layer 1).

Runs `robots.txt → homepage → telemetry URL` with human-like sleeps,
classifies bot signals, and computes the adaptive polling delay.

Policy: detection only — we never solve or bypass anything we find.
"""

from __future__ import annotations

import asyncio
import logging
import random
from dataclasses import dataclass, field

import httpx

from ..config import MOUNT_MAX_DELAY_S, MOUNT_MIN_DELAY_S, STEALTH_UA_POOL

log = logging.getLogger(__name__)

_BOT_HEADER_MARKERS = ("cf-ray", "cf-mitigated", "x-datadome", "x-captcha")
_BOT_BODY_MARKERS = ("datadome", "just a moment", "checking your browser",
                     "captcha", "access denied")
_CHALLENGE_STATUS = (401, 403, 429, 503)


@dataclass
class ProbeResult:
    origin: str
    is_bot_protected: bool = False
    detected_rate_limit: bool = False
    retry_after_s: float | None = None
    adaptive_delay_s: float = field(
        default=(MOUNT_MIN_DELAY_S + MOUNT_MAX_DELAY_S) / 2
    )
    notes: list[str] = field(default_factory=list)


def compute_adaptive_delay(
    is_bot_protected: bool,
    retry_after_s: float | None = None,
    *,
    min_s: float = MOUNT_MIN_DELAY_S,
    max_s: float = MOUNT_MAX_DELAY_S,
) -> float:
    """Adaptive delay: bot-protected without Retry-After biases 70% slow
    (MIN + 0.7*(MAX-MIN)); Retry-After wins when present; else midpoint."""
    if retry_after_s is not None:
        return max(min_s, min(retry_after_s, max_s * 4))
    if is_bot_protected:
        return min_s + 0.7 * (max_s - min_s)
    return (min_s + max_s) / 2


async def probe_origin(
    origin: str,
    *,
    telemetry_path: str = "/favicon.ico",
    timeout: float = 8.0,
    transport: httpx.AsyncClient | None = None,
) -> ProbeResult:
    """Warm-up sequence with classification. Never raises, never bypasses."""
    result = ProbeResult(origin=origin.rstrip("/"))
    headers = {"User-Agent": STEALTH_UA_POOL[0]}

    async with (
        transport
        if transport is not None
        else httpx.AsyncClient(timeout=timeout, http2=False, follow_redirects=True)
    ) as client:
        for path in ("/robots.txt", "/", telemetry_path):
            url = f"{result.origin}{path}"
            try:
                resp = await client.get(url, headers=headers)
            except Exception as exc:  # noqa: BLE001
                result.notes.append(f"{path}: {type(exc).__name__}")
                await asyncio.sleep(random.uniform(0.2, 0.8))
                continue

            hdr_l = {k.lower(): v for k, v in resp.headers.items()}
            body_head = resp.text[:500].lower() if resp.text else ""

            if any(m in hdr_l for m in _BOT_HEADER_MARKERS):
                result.is_bot_protected = True
                result.notes.append(f"{path}: bot header marker")
            if any(m in body_head for m in _BOT_BODY_MARKERS):
                result.is_bot_protected = True
                result.notes.append(f"{path}: bot body marker")
            if resp.status_code in _CHALLENGE_STATUS:
                result.notes.append(f"{path}: http {resp.status_code}")
                if resp.status_code == 429:
                    result.detected_rate_limit = True
                    ra = resp.headers.get("Retry-After")
                    if ra:
                        try:
                            result.retry_after_s = float(ra)
                        except ValueError:
                            pass
                if resp.status_code in (401, 403, 503):
                    result.is_bot_protected = True

            await asyncio.sleep(random.uniform(0.2, 0.8))

    result.adaptive_delay_s = compute_adaptive_delay(
        result.is_bot_protected, result.retry_after_s
    )
    if result.is_bot_protected:
        log.info(
            "probe %s: bot-protected=%s rate_limit=%s adaptive=%.2fs",
            result.origin, result.is_bot_protected,
            result.detected_rate_limit, result.adaptive_delay_s,
        )
    return result
