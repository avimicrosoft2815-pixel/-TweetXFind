"""Channel registry — name → instance, plus the requires_key audit."""

from __future__ import annotations

from .base import BaseChannel, ChannelContext
from .news import (
    AlJazeeraChannel,
    BBCChannel,
    DDGNewsChannel,
    ReutersChannel,
)
from .keyless_feeds import GdeltNewsChannel, MastodonPublicChannel
from .openweb import RedditChannel, ThreadsChannel
from .x_twitter import XChannel

__all__ = [
    "BaseChannel",
    "ChannelContext",
    "all_channels",
    "channel_by_name",
    "channel_names",
    "registry_audit",
]

_REGISTRY: dict[str, BaseChannel] = {}


def _register(channel: BaseChannel) -> None:
    _REGISTRY[channel.name] = channel


def _build() -> None:
    if _REGISTRY:
        return
    for cls in (
        XChannel,
        RedditChannel,
        ThreadsChannel,
        DDGNewsChannel,
        BBCChannel,
        ReutersChannel,
        AlJazeeraChannel,
        GdeltNewsChannel,
        MastodonPublicChannel,
    ):
        _register(cls())


def all_channels() -> list[BaseChannel]:
    _build()
    return list(_REGISTRY.values())


def channel_by_name(name: str) -> BaseChannel | None:
    _build()
    return _REGISTRY.get(name)


def channel_names() -> list[str]:
    _build()
    return list(_REGISTRY.keys())


def registry_audit() -> list[str]:
    """Return a list of policy violations (empty = clean).

    Every registered channel must declare requires_key = None.
    """
    _build()
    problems: list[str] = []
    for ch in _REGISTRY.values():
        if getattr(ch, "requires_key", "MISSING") is not None:
            problems.append(
                f"channel {ch.name!r} declares requires_key={ch.requires_key!r} "
                "(must be None)"
            )
    return problems
