"""Shared fixtures: isolated store, fake engines, fake hydration transport.

The suite NEVER touches the network — every transport is injected.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Ensure the repo root is importable when running from anywhere.
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@pytest.fixture()
def memory_store(tmp_path, monkeypatch):
    """Fresh in-memory-ish store per test (file-backed in tmp to allow WAL)."""
    from tweetxfind import store as store_mod

    store_mod.reset_store_for_tests()
    s = store_mod.Store(tmp_path / "test.db")
    monkeypatch.setattr(store_mod, "_store", s)
    yield s
    store_mod.reset_store_for_tests()


@pytest.fixture()
def fresh_breaker():
    """A clean circuit breaker (state reset in place — modules bind the
    singleton at import time, so we clear its state, not the object)."""
    from tweetxfind.circuit import breaker

    breaker._backends.clear()
    yield breaker
    breaker._backends.clear()


@pytest.fixture()
def fake_search_factory():
    """Build a set_search_fn-compatible callable from a backend→hits map.

    The map values may be lists (return them) or Exception instances (raise).
    """
    from tweetxfind import engines

    def install(mapping: dict, *, call_log: list | None = None):
        def fn(backend: str, query: str, kwargs: dict):
            if call_log is not None:
                call_log.append((backend, query, kwargs))
            val = mapping.get(backend, [])
            if isinstance(val, Exception):
                raise val
            # Allow callables for dynamic behaviour
            if callable(val):
                return val(query, kwargs)
            return val

        engines.set_search_fn(fn)
        return fn

    yield install
    engines.set_search_fn(None)


@pytest.fixture()
def fake_transport():
    """Replace the hydration HTTP transport with a URL→response stub."""
    from tweetxfind import hydration
    import httpx

    class FakeResp:
        def __init__(self, status_code=200, json_data=None, text=""):
            self.status_code = status_code
            self._json = json_data
            self.text = text

        def json(self):
            if self._json is None:
                raise ValueError("no json")
            return self._json

    def install(routes: dict):
        """routes: url_substring → FakeResp | Exception | callable(url)."""
        def fn(url: str, timeout: float):
            for key, val in routes.items():
                if key in url:
                    if isinstance(val, Exception):
                        raise val
                    if callable(val):
                        return val(url)
                    return val
            return FakeResp(status_code=404, json_data=None)

        hydration.set_transport(fn)
        return fn

    yield install
    hydration.set_transport(None)


@pytest.fixture()
def no_store(monkeypatch):
    """Make get_store raise so code paths treat the store as unavailable."""
    from tweetxfind import store as store_mod

    def _boom(*a, **k):
        raise RuntimeError("store disabled for test")

    monkeypatch.setattr(store_mod, "get_store", _boom)
    yield
