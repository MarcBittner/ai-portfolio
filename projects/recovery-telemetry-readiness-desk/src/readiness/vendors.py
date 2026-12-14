"""Three fake vendor APIs with the behaviours a real integration has to survive.

Each vendor is a deterministic in-process object: paged lists, a short-lived token, a rate
limit, and (when switched on) a renamed field in the middle of a run.
"""

from __future__ import annotations

from dataclasses import dataclass, field

NOW = 1_800_000_000  # fixed "current time" so every run is reproducible
HOUR = 3600

ASSETS = [
    # name, tier, site, depends_on
    ("sql-core-01", "data", "azure-eastus", []),
    ("sql-core-02", "data", "onprem-dc1", []),
    ("ad-dc-01", "identity", "onprem-dc1", []),
    ("ad-dc-02", "identity", "azure-eastus", []),
    ("app-orders-01", "app", "azure-eastus", ["sql-core-01", "ad-dc-02"]),
    ("app-billing-01", "app", "onprem-dc1", ["sql-core-02", "ad-dc-01"]),
    ("app-portal-01", "app", "azure-eastus", ["app-orders-01"]),
    ("file-share-01", "data", "onprem-dc1", ["ad-dc-01"]),
    ("hv-host-07", "infra", "onprem-dc1", []),
    ("web-edge-01", "edge", "azure-eastus", ["app-portal-01"]),
]

# Ground truth per asset: hours since last good backup, immutable copy, snapshot age, edr on
TRUTH = {
    "sql-core-01": (3, True, 2, True),
    "sql-core-02": (70, True, 5, True),
    "ad-dc-01": (5, False, 4, True),
    "ad-dc-02": (6, True, 3, True),
    "app-orders-01": (9, True, 6, True),
    "app-billing-01": (30, True, 40, False),
    "app-portal-01": (8, True, 7, True),
    "file-share-01": (26, True, 12, True),
    "hv-host-07": (4, True, 1, True),
    "web-edge-01": (10, False, 9, False),
}


class Unauthorized(Exception):
    pass


class RateLimited(Exception):
    def __init__(self, retry_after: int):
        self.retry_after = retry_after


@dataclass
class Vendor:
    name: str
    page_size: int
    token_ttl_calls: int
    burst: int
    drift: bool = False
    calls: int = 0
    token: str = ""
    token_uses: int = 0
    window_calls: int = 0
    _rows: list[dict] = field(default_factory=list)

    def login(self) -> str:
        self.token = f"{self.name}-tok-{self.calls}"
        self.token_uses = 0
        return self.token

    def _check(self, token: str, now_s: int) -> None:
        self.calls += 1
        if token != self.token or self.token_uses >= self.token_ttl_calls:
            raise Unauthorized(self.name)
        self.token_uses += 1
        if now_s // 10 != getattr(self, "_win", None):
            self._win = now_s // 10
            self.window_calls = 0
        self.window_calls += 1
        if self.window_calls > self.burst:
            raise RateLimited(10 - now_s % 10)

    def page(self, token: str, cursor: int, now_s: int) -> dict:
        self._check(token, now_s)
        chunk = self._rows[cursor: cursor + self.page_size]
        nxt = cursor + self.page_size
        key = "items" if not self.drift else "data"
        return {key: chunk, "next": nxt if nxt < len(self._rows) else None}


def _backup_rows(drift: bool) -> list[dict]:
    rows = []
    for name, *_ in ASSETS:
        age, immutable, _snap, _edr = TRUTH[name]
        ts = NOW - age * HOUR
        if drift:
            rows.append({"hostname": name, "lastSuccessfulBackup": ts * 1000,
                         "immutableCopy": immutable})
        else:
            rows.append({"hostname": name, "last_success": ts, "immutable": immutable})
    return rows


def _hv_rows() -> list[dict]:
    return [{"vm": n, "snapshot_age_h": TRUTH[n][2]} for n, *_ in ASSETS if n != "hv-host-07"]


def _edr_rows() -> list[dict]:
    rows = [{"device": n.upper() + ".corp.example", "sensor": "online" if TRUTH[n][3] else "offline"}
            for n, *_ in ASSETS]
    return rows


def build(drift: bool = False) -> dict[str, Vendor]:
    b = Vendor("backup", page_size=4, token_ttl_calls=2, burst=100, drift=drift)
    b._rows = _backup_rows(drift)
    h = Vendor("hypervisor", page_size=5, token_ttl_calls=100, burst=1)
    h._rows = _hv_rows()
    e = Vendor("edr", page_size=3, token_ttl_calls=100, burst=100)
    e._rows = _edr_rows()
    return {"backup": b, "hypervisor": h, "edr": e}
