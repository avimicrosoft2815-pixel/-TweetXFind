"""Per-backend circuit breaker — detect challenges and DROP, never bypass.

Policy (ULTRA_PROMPT.md §0.3): 2 CAPTCHA markers or 3 errors on a backend
opens its breaker for the rest of the session. Empty results are NOT errors.
Thread-safe: channels call from event-loop threads and tests from workers.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from enum import Enum

from .config import BREAKER_MAX_CAPTCHA, BREAKER_MAX_ERRORS

CAPTCHA_MARKERS: tuple[str, ...] = (
    "captcha",
    "unusual traffic",
    "sorry/index",
    "g-recaptcha",
    "verify you are human",
    "anubis",
    "cf-challenge",
    "datadome",
)


class BreakerState(str, Enum):
    CLOSED = "closed"
    OPEN = "open"


@dataclass
class _BackendStats:
    state: BreakerState = BreakerState.CLOSED
    errors: int = 0
    captcha_hits: int = 0
    trips: int = 0
    last_reason: str | None = None


@dataclass
class CircuitBreaker:
    """Registry of per-backend breakers (shared across the process)."""

    max_errors: int = BREAKER_MAX_ERRORS
    max_captcha: int = BREAKER_MAX_CAPTCHA
    _backends: dict[str, _BackendStats] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def _stats(self, backend: str) -> _BackendStats:
        with self._lock:
            if backend not in self._backends:
                self._backends[backend] = _BackendStats()
            return self._backends[backend]

    # -- queries -----------------------------------------------------------

    def is_open(self, backend: str) -> bool:
        return self._stats(backend).state is BreakerState.OPEN

    def state(self, backend: str) -> str:
        return self._stats(backend).state.value

    def snapshot(self) -> dict[str, str]:
        with self._lock:
            return {k: v.state.value for k, v in sorted(self._backends.items())}

    def detail(self) -> dict[str, dict[str, object]]:
        with self._lock:
            return {
                k: {
                    "state": v.state.value,
                    "errors": v.errors,
                    "captcha_hits": v.captcha_hits,
                    "trips": v.trips,
                    "last_reason": v.last_reason,
                }
                for k, v in sorted(self._backends.items())
            }

    # -- transitions -------------------------------------------------------

    def allow(self, backend: str) -> bool:
        """True if the backend may be called."""
        return not self.is_open(backend)

    def record_success(self, backend: str) -> None:
        with self._lock:
            st = self._backends.setdefault(backend, _BackendStats())
            st.errors = 0
            st.captcha_hits = 0

    def record_error(self, backend: str, reason: str = "") -> bool:
        """Record a transport/parse error. Returns True if breaker OPENED."""
        with self._lock:
            st = self._backends.setdefault(backend, _BackendStats())
            if st.state is BreakerState.OPEN:
                return False
            st.errors += 1
            st.last_reason = reason or "error"
            if st.errors >= self.max_errors:
                st.state = BreakerState.OPEN
                st.trips += 1
                return True
            return False

    def record_captcha(self, backend: str, reason: str = "captcha") -> bool:
        """Record a CAPTCHA/challenge sighting. Returns True if breaker OPENED.

        This is the ONLY sanctioned response to a challenge: stop calling.
        """
        with self._lock:
            st = self._backends.setdefault(backend, _BackendStats())
            if st.state is BreakerState.OPEN:
                return False
            st.captcha_hits += 1
            st.last_reason = reason
            if st.captcha_hits >= self.max_captcha:
                st.state = BreakerState.OPEN
                st.trips += 1
                return True
            return False

    def reset(self, backend: str | None = None) -> None:
        """Manual recovery (ops endpoint). None resets everything."""
        with self._lock:
            if backend is None:
                self._backends.clear()
            else:
                self._backends.pop(backend, None)


def looks_like_challenge(status_code: int | None, body: str) -> str | None:
    """Return a reason string if the response is a CAPTCHA/challenge, else None."""
    if status_code in (429, 503):
        lowered = (body or "").lower()
        for marker in CAPTCHA_MARKERS:
            if marker in lowered:
                return f"http {status_code} + '{marker}'"
        return f"http {status_code}"
    if status_code in (401, 403):
        lowered = (body or "").lower()
        for marker in CAPTCHA_MARKERS:
            if marker in lowered:
                return f"http {status_code} + '{marker}'"
    lowered = (body or "").lower()
    for marker in CAPTCHA_MARKERS:
        if marker in lowered:
            return f"body marker '{marker}'"
    return None


# Process-wide singleton (channels import this).
breaker = CircuitBreaker()
