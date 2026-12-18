"""Store: hydration TTL cache, ledger continuity, search log."""

from __future__ import annotations

import time


def test_hydration_roundtrip(memory_store):
    memory_store.set_hydration("123", {"text": "hello", "tier": 1}, tier=1, ttl_s=60)
    got = memory_store.get_hydration("123")
    assert got is not None
    assert got["text"] == "hello"


def test_hydration_expiry(memory_store):
    memory_store.set_hydration("1", {"text": "x"}, tier=1, ttl_s=-1)
    assert memory_store.get_hydration("1") is None


def test_hydration_overwrite(memory_store):
    memory_store.set_hydration("1", {"v": 1}, tier=1, ttl_s=60)
    memory_store.set_hydration("1", {"v": 2}, tier=2, ttl_s=60)
    assert memory_store.get_hydration("1")["v"] == 2


def test_ledger_upsert_and_counts(memory_store):
    memory_store.record_result(url="https://x.com/a/status/1", channel="x")
    memory_store.record_result(url="https://x.com/a/status/1", channel="x")
    memory_store.record_result(url="https://bbc.co.uk/news/2", channel="bbc")
    stats = memory_store.ledger_stats()
    assert stats["total"] == 2
    assert stats["recurring"] == 1
    assert stats["by_channel"]["x"] == 1
    assert stats["by_channel"]["bbc"] == 1


def test_search_log(memory_store):
    sid = memory_store.begin_search("q1", "24h", 50)
    assert sid > 0
    memory_store.finish_search(sid, 7)
    stats = memory_store.stats()
    assert stats["searches_logged"] == 1
    assert stats["last_search"]["result_count"] == 7
    assert stats["last_search"]["q"] == "q1"


def test_stats_shape(memory_store):
    s = memory_store.stats()
    for key in ("hydration_cached", "searches_logged", "ledger", "path", "utc_now"):
        assert key in s


def test_thread_safety_smoke(memory_store):
    import threading

    def writer(n):
        for i in range(20):
            memory_store.record_result(
                url=f"https://example.com/{n}/{i}", channel="test"
            )

    threads = [threading.Thread(target=writer, args=(n,)) for n in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert memory_store.ledger_stats()["total"] == 80
