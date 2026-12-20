#!/usr/bin/env python3
"""POC launcher: the real TweetXFind server with one deterministic fixture channel.

The build sandbox cannot reach the live sources, so this launcher replaces the
live channels with one fixture channel whose results have known ages. It exists
to demonstrate the pipeline end to end (query, stream, bucket counts, chips).
It is not used in production.

Usage: python scripts/poc/fixture_server.py --port 8011
"""

from __future__ import annotations

import argparse
from datetime import timedelta

import uvicorn

from tweetxfind import channels as reg
from tweetxfind.channels.base import BaseChannel
from tweetxfind.models import SearchResult

# (hours before now, label). None means the post has no timestamp.
# A negative value means a timestamp in the future.
FIXTURE_AGES = [
    (2, "fresh-a"),
    (5, "fresh-b"),
    (30, "day-two"),
    (60, "day-three"),
    (100, "older-week"),
    (None, "undated"),
    (-3, "future"),
]


class FixtureChannel(BaseChannel):
    name = "fixture"
    label = "Fixture"
    source = "fixture"
    default_enabled = True

    async def run(self, ctx) -> int:
        now = ctx.now_ist
        emitted = 0
        for hours, label in FIXTURE_AGES:
            published = None if hours is None else now - timedelta(hours=hours)
            url = f"https://example.invalid/post/{label}"
            ctx.emit(
                SearchResult(
                    url=url,
                    canonical_url=url,
                    title=f"Fixture post {label}",
                    snippet=f"Deterministic fixture for query {ctx.plan.q_search}",
                    channel=self.name,
                    source=self.label,
                    published_at=published,
                    published_raw=None if published is None else published.isoformat(),
                    engine="fixture",
                )
            )
            emitted += 1
        return emitted


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8011)
    args = parser.parse_args()
    reg._build()
    reg._REGISTRY.clear()
    reg._REGISTRY["fixture"] = FixtureChannel()
    from tweetxfind.server import app

    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
