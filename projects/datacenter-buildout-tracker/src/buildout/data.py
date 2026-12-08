"""Synthetic build-out of three sites. TODAY is fixed so every number reproduces."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, timedelta

TODAY = date(2026, 2, 24)
RECEIVE_DAYS, RACK_DAYS, BURNIN_DAYS = 3, 4, 5
READY_AFTER_ARRIVAL = RECEIVE_DAYS + RACK_DAYS + BURNIN_DAYS
POWER_HEADROOM = 0.8
MAX_OVERSUB = 3.0
MIN_CARRIERS = 2
UPLINK_GBPS = 100
STUCK_DAYS, STUCK_FAILS = 5, 3
MAX_BLAST_RACKS = 3
MAX_BLAST_CORES_PCT = 20.0
MAX_BLAST_CAPEX_PCT = 15.0
CARRIER_LEAD_DAYS = 30


@dataclass
class Site:
    id: str
    city: str
    feed_kw: int
    carriers: int
    need_by: date
    spine_free: int
    carrier_ready: date | None = None


@dataclass
class Rack:
    id: str
    site: str
    role: str
    hosts: int
    kw: int
    uplinks: int
    host_gbps: int
    cores_per_host: int
    priority: int
    phase: int = 1

    @property
    def cores(self) -> int:
        return self.hosts * self.cores_per_host


@dataclass
class PO:
    id: str
    site: str
    part: str
    qty: int
    unit_usd: int
    vendor: str
    order: date
    lead_days: int
    alt_vendor: str
    alt_lead_days: int
    alt_premium_pct: int
    slip_days: int = 0
    resourced: bool = False

    @property
    def arrival(self) -> date:
        if self.resourced:
            return TODAY + timedelta(days=self.lead_days)
        return self.order + timedelta(days=self.lead_days + self.slip_days)

    @property
    def delivered(self) -> bool:
        return self.arrival <= TODAY

    @property
    def value(self) -> int:
        return self.qty * self.unit_usd


@dataclass
class BurnIn:
    host: str
    rack: str
    days: int
    fails: int
    state: str = "burn-in"


def seed() -> tuple[list[Site], list[Rack], list[PO], list[BurnIn]]:
    sites = [
        Site("fra1", "Frankfurt", 120, 2, date(2026, 4, 20), 12),
        Site("sin1", "Singapore", 70, 1, date(2026, 5, 4), 8),
        Site("iad2", "Ashburn", 100, 2, date(2026, 3, 20), 8),
    ]
    racks = [
        Rack("fra1-r01", "fra1", "compute", 12, 12, 2, 25, 64, 1),
        Rack("fra1-r02", "fra1", "compute", 12, 12, 2, 25, 64, 2),
        Rack("fra1-r03", "fra1", "compute", 12, 12, 2, 25, 64, 3),
        Rack("fra1-r04", "fra1", "storage", 12, 10, 2, 25, 32, 4),
        Rack("sin1-r01", "sin1", "compute", 12, 12, 2, 25, 64, 1),
        Rack("sin1-r02", "sin1", "compute", 12, 12, 2, 25, 64, 2),
        Rack("sin1-r03", "sin1", "compute", 12, 12, 2, 25, 64, 3),
        Rack("sin1-r04", "sin1", "compute", 12, 12, 2, 25, 64, 4),
        Rack("sin1-r05", "sin1", "storage", 12, 10, 2, 25, 32, 5),
        Rack("iad2-r01", "iad2", "compute", 12, 12, 2, 25, 64, 1),
        Rack("iad2-r02", "iad2", "compute", 12, 12, 2, 25, 64, 2),
        Rack("iad2-r03", "iad2", "compute", 20, 14, 2, 50, 64, 3),
        Rack("iad2-r04", "iad2", "storage", 12, 10, 2, 25, 32, 4),
    ]
    pos = [
        PO("PO-2201", "fra1", "servers", 24, 21000, "Vendor A", date(2025, 12, 29), 56,
           "Vendor B", 42, 12),
        PO("PO-2204", "fra1", "ToR switches", 6, 38000, "Vendor C", date(2026, 1, 5), 49,
           "Vendor D", 35, 15),
        PO("PO-2203", "fra1", "optics", 96, 220, "Vendor E", date(2026, 1, 12), 56,
           "Vendor F", 35, 18),
        PO("PO-2205", "sin1", "cables", 400, 45, "Vendor G", date(2026, 1, 13), 35,
           "Vendor H", 28, 10),
        PO("PO-2207", "sin1", "PDUs", 40, 900, "Vendor I", date(2026, 1, 20), 42,
           "Vendor J", 30, 14),
        PO("PO-2206", "sin1", "servers", 20, 21000, "Vendor A", date(2026, 1, 27), 56,
           "Vendor B", 42, 12),
        PO("PO-2208", "iad2", "servers", 40, 21000, "Vendor A", date(2025, 12, 22), 49,
           "Vendor B", 42, 12),
        PO("PO-2210", "iad2", "ToR switches", 6, 38000, "Vendor C", date(2026, 1, 6), 49,
           "Vendor D", 35, 15),
    ]
    burnin = [
        BurnIn("fra1-r01-h02", "fra1-r01", 2, 0),
        BurnIn("iad2-r02-h05", "iad2-r02", 6, 1),
        BurnIn("iad2-r04-h03", "iad2-r04", 8, 4),
        BurnIn("iad2-r04-h07", "iad2-r04", 8, 3),
        BurnIn("iad2-r04-h11", "iad2-r04", 7, 5),
    ]
    return sites, racks, pos, burnin


def to_dict(o) -> dict:
    d = asdict(o)
    return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in d.items()}
