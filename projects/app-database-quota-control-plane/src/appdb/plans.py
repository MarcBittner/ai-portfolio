from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Plan:
    name: str
    storage_kb: int
    per_second: float
    burst: int
    query_ms: int
    max_rows: int

    def public(self) -> dict:
        return asdict(self)


PLANS = {
    "free": Plan("free", storage_kb=256, per_second=5, burst=10, query_ms=100, max_rows=100),
    "pro": Plan("pro", storage_kb=2048, per_second=20, burst=40, query_ms=400, max_rows=1000),
}
