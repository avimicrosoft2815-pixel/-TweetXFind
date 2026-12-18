"""Engines wrapper: breaker discipline, empty≠error, injected transport."""

from __future__ import annotations

from tweetxfind import engines
from tweetxfind.circuit import CircuitBreaker
from tweetxfind import circuit as circuit_mod


def test_search_backend_success(fake_search_factory, fresh_breaker):
    fake_search_factory({"yahoo": [{"href": "https://x.com/a/status/1", "title": "t"}]})
    res = engines.search_backend("yahoo", "site:x.com test")
    assert len(res.hits) == 1
    assert res.error is None and res.empty is False


def test_empty_results_not_an_error(fake_search_factory, fresh_breaker):
    fake_search_factory({"yahoo": []})
    res = engines.search_backend("yahoo", "site:x.com nothing")
    assert res.empty is True
    assert res.error is None
    # breaker untouched after many empties
    for _ in range(10):
        engines.search_backend("yahoo", "site:x.com nothing")
    assert fresh_breaker.allow("text:yahoo")


def test_ddgs_no_results_exception_not_a_strike(fake_search_factory, fresh_breaker):
    class DDGSException(Exception):
        pass

    fake_search_factory({"duckduckgo": DDGSException("No results found.")})
    for _ in range(10):
        res = engines.search_backend("duckduckgo", "q")
        assert res.empty is True
        assert res.error is None
    assert fresh_breaker.allow("text:duckduckgo")


def test_errors_trip_breaker(fake_search_factory, fresh_breaker):
    class Boom(Exception):
        pass

    fake_search_factory({"brave": Boom("connection reset")})
    engines.search_backend("brave", "q")
    engines.search_backend("brave", "q")
    res = engines.search_backend("brave", "q")
    assert res.breaker_opened is True
    # 4th call blocked before transport
    res2 = engines.search_backend("brave", "q")
    assert res2.breaker_open is True
    assert not fresh_breaker.allow("text:brave")


def test_captcha_trips_faster(fake_search_factory, fresh_breaker):
    class Captcha(Exception):
        pass

    fake_search_factory({"startpage": Captcha("unusual traffic g-recaptcha")})
    engines.search_backend("startpage", "q")
    res = engines.search_backend("startpage", "q")
    assert res.captcha is not None
    assert res.breaker_opened is True


def test_news_backend(fake_search_factory, fresh_breaker):
    fake_search_factory({"news": [{"url": "https://bbc.co.uk/x", "title": "n"}]})
    res = engines.search_news("technology")
    assert len(res.hits) == 1


def test_news_no_results(fake_search_factory, fresh_breaker):
    class DDGSException(Exception):
        pass

    fake_search_factory({"news": DDGSException("No results found.")})
    res = engines.search_news("zzzz")
    assert res.empty is True
    assert fresh_breaker.allow("news:ddg")


def test_filter_requires_href_or_url(fake_search_factory, fresh_breaker):
    fake_search_factory({"yahoo": [{"title": "no link"}, {"href": "https://x.com/a/status/9"}]})
    res = engines.search_backend("yahoo", "q")
    assert len(res.hits) == 1


def test_available_backends():
    backends = engines.available_text_backends()
    assert "yahoo" in backends and "brave" in backends
