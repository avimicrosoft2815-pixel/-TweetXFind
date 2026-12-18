"""Channel contract: every discovery source implements BaseChannel."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime

from ..query import QueryPlan


@dataclass
class ChannelContext:
    """Everything a channel needs for one search invocation."""

    plan: QueryPlan
    window: str                     # 24h | 7d | 10d | 30d | any
    depth: int                      # per-node result budget
    now_ist: datetime
    # Arrival sink: channels push raw hits here as soon as they are filtered.
    # The orchestrator owns scoring + SSE emission.
    emit: callable = field(repr=False, default=lambda result: None)


class BaseChannel(ABC):
    """A zero-key discovery source."""

    name: str = "base"
    label: str = "Base"
    source: str = ""
    requires_key: None = None        # POLICY: must stay None (audit gate)
    default_enabled: bool = True

    @abstractmethod
    async def run(self, ctx: ChannelContext) -> int:
        """Execute discovery for ctx.plan; push results via ctx.emit().

        Returns the number of results emitted. Implementations must:
          * swallow their own errors (return 0) — never crash the stream;
          * honour the circuit breaker before any network call;
          * apply the IST window filter before emitting.
        """

    def describe(self) -> dict[str, object]:
        return {
            "name": self.name,
            "label": self.label,
            "source": self.source,
            "requires_key": self.requires_key,
            "default_enabled": self.default_enabled,
        }
