"""Mounting layer: durable zero-key feed acquisition (Reports 4 & 6)."""

from .behavioral_prober import ProbeResult, compute_adaptive_delay, probe_origin
from .coordinator import Coordinator, coordinator
from .stealth_client import StealthClient
from .stream_mounter import StreamMounter
from .telemetry_ingress import FeedItem, fetch_bbc, fetch_from_coordinator, fetch_reuters

__all__ = [
    "Coordinator",
    "FeedItem",
    "ProbeResult",
    "StealthClient",
    "StreamMounter",
    "coordinator",
    "compute_adaptive_delay",
    "fetch_bbc",
    "fetch_from_coordinator",
    "fetch_reuters",
    "probe_origin",
]
