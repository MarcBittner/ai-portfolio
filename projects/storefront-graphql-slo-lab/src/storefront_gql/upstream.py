"""Simulated upstream services behind the aggregation layer.

Latency is simulated on a virtual clock (no sleeping) so fault experiments are fast and deterministic. A request that exceeds the per-call timeout counts as a timeout, exactly as a real client would see it.
"""
from __future__ import annotations

import random
import threading
from dataclasses import dataclass, field

TIMEOUT_MS = 400
BREAKER_THRESHOLD = 5
BREAKER_COOLDOWN = 8


class UpstreamError(Exception):
    def __init__(self, service: str, kind: str):
        super().__init__(f"{service}: {kind}")
        self.service = service
        self.kind = kind


@dataclass
class Upstream:
    name: str
    base_ms: int
    critical: bool
    mode: str = "ok"
    consecutive: int = 0
    open_for: int = 0
    calls: int = 0
    failures: int = 0
    rng: random.Random = field(default_factory=lambda: random.Random(7))
    lock: threading.Lock = field(default_factory=threading.Lock)

    def call(self, fn):
        with self.lock:
            self.calls += 1
            if self.open_for > 0:
                self.open_for -= 1
                self.failures += 1
                raise UpstreamError(self.name, "circuit open")
            latency = self.base_ms + self.rng.randint(0, self.base_ms // 2)
            failure = None
            if self.mode == "down":
                failure = "connection refused"
            elif self.mode == "slow":
                latency += 900
            elif self.mode == "flaky" and self.rng.random() < 0.5:
                failure = "HTTP 503"
            if failure is None and latency > TIMEOUT_MS:
                failure = "timeout"
                latency = TIMEOUT_MS
            if failure:
                self.failures += 1
                self.consecutive += 1
                if self.consecutive >= BREAKER_THRESHOLD:
                    self.open_for = BREAKER_COOLDOWN
                    self.consecutive = 0
                raise UpstreamError(self.name, failure)
            self.consecutive = 0
        return fn(), latency

    def state(self) -> dict:
        breaker = "open" if self.open_for > 0 else "closed"
        return {"name": self.name, "critical": self.critical, "mode": self.mode, "breaker": breaker, "calls": self.calls, "failures": self.failures, "base_ms": self.base_ms}


CATALOG = {
    "sku-deck-screws": ("Exterior deck screws, 3 in, 350 ct", 24.98, 120),
    "sku-pt-board": ("Pressure-treated deck board, 2x6x8", 14.48, 300),
    "sku-joist-hanger": ("Galvanized joist hanger, 2x6", 1.89, 800),
    "sku-post-base": ("Adjustable post base, 4x4", 12.97, 60),
    "sku-stain": ("Semi-transparent deck stain, 1 gal", 38.00, 45),
    "sku-drill": ("18V cordless drill kit", 99.00, 22),
    "sku-bit-set": ("Impact bit set, 40 pc", 17.98, 90),
    "sku-paint-white": ("Interior paint, white, 1 gal", 29.98, 150),
    "sku-roller": ("Paint roller kit, 9 in", 8.97, 200),
    "sku-tape": ("Painter's tape, 1.88 in", 6.48, 400),
    "sku-drop-cloth": ("Canvas drop cloth, 9x12", 15.98, 70),
    "sku-faucet": ("Pull-down kitchen faucet", 89.00, 18),
    "sku-supply-line": ("Braided supply line, 20 in", 7.98, 250),
    "sku-plumber-tape": ("PTFE thread seal tape", 1.48, 500),
}

ORDERS = {
    "ord-1001": {"customer": "u-ana", "placed_days_ago": 6, "status": "delivered", "lines": [("l1", "sku-deck-screws", 2), ("l2", "sku-pt-board", 12), ("l3", "sku-stain", 1)]},
    "ord-1002": {"customer": "u-ben", "placed_days_ago": 41, "status": "delivered", "lines": [("l1", "sku-drill", 1), ("l2", "sku-bit-set", 1)]},
    "ord-1003": {"customer": "u-ana", "placed_days_ago": 1, "status": "processing", "lines": [("l1", "sku-faucet", 1), ("l2", "sku-supply-line", 2), ("l3", "sku-plumber-tape", 3)]},
}

LISTS = {
    "u-ana": [{"id": "list-1", "name": "Back deck rebuild", "items": [("sku-pt-board", 20), ("sku-joist-hanger", 16)]}],
    "u-ben": [{"id": "list-2", "name": "Garage shelves", "items": [("sku-drill", 1)]}],
}

PRO_ACCOUNTS = {
    "pro-77": {"company": "Alder Ridge Builders", "tier": "Pro Xtra", "credit_limit": 25000.0, "balance": 8120.55, "open_quotes": 3, "recent": [("ord-8842", 1840.20), ("ord-8790", 612.00), ("ord-8755", 3320.75)]},
}

USERS = {"u-ana": "pro-77"}


def build_upstreams() -> dict[str, Upstream]:
    return {u.name: u for u in (Upstream("orders", 60, True), Upstream("catalog", 40, True), Upstream("returns-policy", 70, False), Upstream("inventory", 90, False), Upstream("lists", 50, True), Upstream("pro-accounts", 80, False))}
