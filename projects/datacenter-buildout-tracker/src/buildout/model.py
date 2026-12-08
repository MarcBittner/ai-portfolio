"""Schedule, power, network and capacity arithmetic. Pure functions, no I/O."""

from __future__ import annotations

from datetime import date, timedelta

from buildout.data import (
    PO,
    POWER_HEADROOM,
    READY_AFTER_ARRIVAL,
    TODAY,
    UPLINK_GBPS,
    Rack,
    Site,
)


def site_ready(site: Site, pos: list[PO]) -> date:
    arrivals = [p.arrival for p in pos if p.site == site.id]
    return max(arrivals) + timedelta(days=READY_AFTER_ARRIVAL)


def slack_days(site: Site, pos: list[PO]) -> int:
    return (site.need_by - site_ready(site, pos)).days


def critical_po(site: Site, pos: list[PO]) -> PO:
    return max((p for p in pos if p.site == site.id), key=lambda p: p.arrival)


def power(site: Site, racks: list[Rack]) -> dict:
    load = sum(r.kw for r in racks if r.site == site.id and r.phase == 1)
    limit = site.feed_kw * POWER_HEADROOM
    return {"load_kw": load, "feed_kw": site.feed_kw, "limit_kw": limit,
            "util": round(load / limit, 3), "over_kw": round(max(load - limit, 0), 1)}


def oversub(rack: Rack) -> float:
    return round(rack.hosts * rack.host_gbps / (rack.uplinks * UPLINK_GBPS), 2)


def site_cores(site_id: str, racks: list[Rack]) -> int:
    return sum(r.cores for r in racks if r.site == site_id and r.phase == 1)


def fleet_cores(racks: list[Rack]) -> int:
    return sum(r.cores for r in racks)


def open_capex(pos: list[PO]) -> int:
    return sum(p.value for p in pos if not p.delivered)


def resource_cost(po: PO) -> int:
    return round(po.value * po.alt_premium_pct / 100)


def resourced_arrival(po: PO) -> date:
    return TODAY + timedelta(days=po.alt_lead_days)
