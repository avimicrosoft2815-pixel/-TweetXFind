"""CLI: `tweetxfind serve|search|health|probe`."""

from __future__ import annotations

import argparse
import asyncio
import json
import sys


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run(
        "tweetxfind.server:app",
        host=args.host,
        port=args.port,
        log_level=args.log_level,
        access_log=not args.quiet,
    )
    return 0


def _cmd_search(args: argparse.Namespace) -> int:
    from .models import SearchRequest
    from .stream import buffered_search

    req = SearchRequest(
        q=args.q,
        window=args.window,
        depth=args.depth,
        channels=tuple(args.channels.split(",")) if args.channels else None,
    )
    result = asyncio.run(buffered_search(req))
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    return 0


def _cmd_health(args: argparse.Namespace) -> int:
    from .health import health_report

    report = health_report()
    print(json.dumps(report.model_dump(mode="json"), indent=2, default=str))
    return 0 if report.status == "ok" else 1


def _cmd_probe(args: argparse.Namespace) -> int:
    """Run the diagnostic probes against live hosts (opt-in, read-only)."""
    from .probe import run_probes

    return asyncio.run(run_probes(which=args.which))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tweetxfind",
        description="Zero-API-key open-web keyword search (TweetXFind).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_serve = sub.add_parser("serve", help="run the search server")
    p_serve.add_argument("--host", default="0.0.0.0")
    p_serve.add_argument("--port", type=int, default=8000)
    p_serve.add_argument("--log-level", default="info")
    p_serve.add_argument("--quiet", action="store_true")
    p_serve.set_defaults(func=_cmd_serve)

    p_search = sub.add_parser("search", help="buffered search from the CLI")
    p_search.add_argument("q")
    p_search.add_argument("--window", default="24h",
                          choices=["24h", "7d", "10d", "30d", "any"])
    p_search.add_argument("--depth", type=int, default=50)
    p_search.add_argument("--channels", default=None,
                          help="comma-separated channel names")
    p_search.set_defaults(func=_cmd_search)

    p_health = sub.add_parser("health", help="side-effect-free health report")
    p_health.set_defaults(func=_cmd_health)

    p_probe = sub.add_parser("probe", help="live diagnostic probes (read-only)")
    p_probe.add_argument("--which", default="all",
                         choices=["all", "hydration", "discovery", "mounts"])
    p_probe.set_defaults(func=_cmd_probe)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
