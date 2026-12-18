# TweetXFind — Channel Contracts

Every channel ships with the same contract:

- `requires_key = None` (audited — `registry_audit()` must return `[]`)
- circuit breaker + per-backend semaphore
- strict IST time parsing
- severity + BM25 scoring (applied centrally by the orchestrator)
- arrival-order SSE emission
- click-through redirect (no server ingestion)

## Registry

| Name | Label | Source | Mechanism |
|---|---|---|---|
| `x` | X / Twitter | x.com | 3-stage: discovery → snowflake pre-filter → tiered hydration |
| `reddit` | Reddit | reddit.com | `site:` queries via engine router |
| `threads` | Threads | threads.net | `site:` queries via engine router |
| `ddg_news` | DDG News | duckduckgo.com | news-vertical search |
| `bbc` | BBC | bbc.com | direct RSS mount (coordinator feed cache) |
| `reuters` | Reuters | reuters.com | direct RSS mount (coordinator feed cache) |
| `aljazeera` | Al Jazeera | aljazeera.com | direct RSS mount (coordinator feed cache) |

## Adding a channel

1. Subclass `BaseChannel` in `tweetxfind/channels/`; set `requires_key = None`.
2. Implement `async def run(self, ctx: ChannelContext) -> int` — emit
   `SearchResult`s via `ctx.emit(...)`, respect `ctx.depth` and
   `ctx.window`, return the emitted count.
3. Register in `tweetxfind/channels/__init__.py` (`_build()`).
4. Add tests in `tests/test_channels.py` (mocked engines/transport only).
5. Run `make audit && make test` — both must pass.

Never add a keyed option without explicit human sign-off.

## Engine router (ddgs backends)

Backends: `yahoo`, `brave`, `mojeek`, `startpage`, `duckduckgo`, `bing`.
Each has an independent breaker key (`text:<backend>`) and semaphore.
Contract: explicit `backend=` always; sync calls wrapped in
`asyncio.to_thread`; catch `DDGSException`; empty results do NOT strike
breakers. CAPTCHA → breaker → drop (never bypass).

## Hydration tiers (X Stage 3)

1. **FxTwitter** — richest payload (text, author, engagement).
2. **X Syndication CDN** — base-36 token.
3. **oEmbed** — minimal but reliable.
4. **Snippet fallback** — search-result text.

Batches of 5, 0.25s pause between batches, 20-minute SQLite TTL cache,
no top-6 cap. Out-of-window tweets are dropped in Stage 2 (snowflake
pre-filter) before any hydration call is made.
