"""Facebook Page channel: fixture getter only, no network, no real token."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from tweetxfind import facebook_pages as fb

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
FAKE_TOKEN = "FIXTURE-TOKEN-NOT-REAL"


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S+0000")


def _getter(routes: dict[str, tuple[int, dict]]):
    """Map a path suffix to (status, body). Records every call URL."""
    calls: list[str] = []

    def get(url, params):
        calls.append(url)
        for suffix, (code, body) in routes.items():
            if url.endswith(suffix):
                return code, body, "v27.0"
        return 404, {"error": {"code": 100, "message": "no route"}}, ""

    get.calls = calls  # type: ignore[attr-defined]
    return get


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    monkeypatch.delenv(fb.TOKEN_ENV, raising=False)
    monkeypatch.delenv(fb.VERSION_ENV, raising=False)


def test_not_configured_makes_no_call():
    get = _getter({})
    res = fb.search_pages("fixture", get=get, now=NOW)
    assert res.status == "not_configured"
    assert get.calls == []


def test_empty_query_makes_no_call():
    get = _getter({})
    res = fb.search_pages("   ", token=FAKE_TOKEN, get=get, now=NOW)
    assert res.status == "empty"
    assert get.calls == []


def test_ok_path_filters_window_and_keyword():
    routes = {
        "pages/search": (200, {"data": [{"id": "111", "name": "Fixture Page",
                                         "link": "https://www.facebook.com/fixture",
                                         "verification_status": "not_verified"}]}),
        "111/feed": (200, {"data": [
            {"id": "p1", "message": "fixture news today", "created_time": _iso(NOW - timedelta(hours=2)),
             "permalink_url": "https://www.facebook.com/fixture/posts/p1"},
            {"id": "p2", "message": "fixture but very old", "created_time": _iso(NOW - timedelta(days=60)),
             "permalink_url": "https://www.facebook.com/fixture/posts/p2"},
            {"id": "p3", "message": "unrelated text", "created_time": _iso(NOW - timedelta(hours=1)),
             "permalink_url": "https://www.facebook.com/fixture/posts/p3"},
        ]}),
    }
    res = fb.search_pages("fixture", window="7d", token=FAKE_TOKEN, get=_getter(routes), now=NOW)
    assert res.status == "ok"
    assert [p["id"] for p in res.posts] == ["p1"]
    assert res.posts[0]["page_name"] == "Fixture Page"
    assert res.pages_checked == 1


def test_token_never_leaks_into_result():
    routes = {
        "pages/search": (200, {"data": [{"id": "111", "name": "P"}]}),
        "111/feed": (200, {"data": [{"id": "p1", "message": "fixture",
                                     "created_time": _iso(NOW)}]}),
    }
    res = fb.search_pages("fixture", token=FAKE_TOKEN, get=_getter(routes), now=NOW)
    assert FAKE_TOKEN not in repr(res)


def test_version_is_in_every_path(monkeypatch):
    monkeypatch.setenv(fb.VERSION_ENV, "v26.0")
    get = _getter({"pages/search": (200, {"data": []})})
    fb.search_pages("fixture", token=FAKE_TOKEN, get=get, now=NOW)
    assert all("/v26.0/" in u for u in get.calls)


@pytest.mark.parametrize("code,expected", [
    (4, "rate_limited"), (32, "rate_limited"), (613, "rate_limited"),
    (190, "token_invalid"), (10, "not_approved"), (200, "not_approved"), (100, "error"),
])
def test_error_mapping(code, expected):
    routes = {"pages/search": (400, {"error": {"code": code, "message": "fixture"}})}
    res = fb.search_pages("fixture", token=FAKE_TOKEN, get=_getter(routes), now=NOW)
    assert res.status == expected


def test_rate_limit_stops_without_retry():
    routes = {"pages/search": (200, {"data": [{"id": "1"}, {"id": "2"}]}),
              "1/feed": (400, {"error": {"code": 4, "message": "limit"}})}
    get = _getter(routes)
    res = fb.search_pages("fixture", token=FAKE_TOKEN, get=get, now=NOW)
    assert res.status == "rate_limited"
    assert not any(u.endswith("2/feed") for u in get.calls)  # stopped at first limit


def test_no_pages_is_empty_not_error():
    routes = {"pages/search": (200, {"data": []})}
    res = fb.search_pages("fixture", token=FAKE_TOKEN, get=_getter(routes), now=NOW)
    assert res.status == "empty"
    assert res.pages_checked == 0


def test_max_pages_limit_respected():
    pages = [{"id": str(i), "name": f"P{i}"} for i in range(10)]
    routes = {"pages/search": (200, {"data": pages})}
    routes.update({f"{i}/feed": (200, {"data": []}) for i in range(10)})
    res = fb.search_pages("fixture", token=FAKE_TOKEN, get=_getter(routes), now=NOW, max_pages=3)
    assert res.pages_checked == 3


def test_not_registered_in_default_channels():
    from tweetxfind.channels import channel_names
    from tweetxfind.config import DEFAULT_CHANNELS
    assert "facebook" not in channel_names()
    assert "facebook" not in DEFAULT_CHANNELS


def test_classify_error_handles_garbage():
    assert fb.classify_error({}, 500) == ("error", "HTTP 500")
    assert fb.classify_error({"error": "text"}, 500)[0] == "error"
