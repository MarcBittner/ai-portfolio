"""Detectors. Each finding carries the computed numbers it rests on."""

from __future__ import annotations

from buildout.data import (
    MAX_OVERSUB,
    MIN_CARRIERS,
    PO,
    STUCK_DAYS,
    STUCK_FAILS,
    BurnIn,
    Rack,
    Site,
)
from buildout.model import critical_po, oversub, power, site_ready, slack_days


def stuck_hosts(burnin: list[BurnIn]) -> list[BurnIn]:
    return [b for b in burnin
            if b.state == "burn-in" and b.days > STUCK_DAYS and b.fails >= STUCK_FAILS]


def detect(sites: list[Site], racks: list[Rack], pos: list[PO], burnin: list[BurnIn]) -> list[dict]:
    out = []
    for s in sites:
        sl = slack_days(s, pos)
        if sl < 0:
            c = critical_po(s, pos)
            out.append({
                "id": "schedule-slip", "severity": "high", "subject": s.id,
                "title": f"{s.id} will be rack-ready {-sl} days after it is needed",
                "evidence": f"{c.id} ({c.part}, {c.vendor}) arrives {c.arrival}; rack-ready "
                            f"{site_ready(s, pos)} against need-by {s.need_by}."})
        p = power(s, racks)
        if p["load_kw"] > p["limit_kw"]:
            out.append({
                "id": "power-n1", "severity": "high", "subject": s.id,
                "title": f"{s.id} cannot lose a feed: load is {p['over_kw']} kW over the limit",
                "evidence": f"{p['load_kw']} kW of racks against {p['limit_kw']:g} kW "
                            f"(80% of one {s.feed_kw} kW feed, so the other feed can carry it)."})
        if s.carriers < MIN_CARRIERS:
            out.append({
                "id": "single-carrier", "severity": "medium", "subject": s.id,
                "title": f"{s.id} has {s.carriers} carrier, the design needs {MIN_CARRIERS}",
                "evidence": "One carrier is a site-wide failure domain for all uplinks."})
    for r in racks:
        o = oversub(r)
        if o > MAX_OVERSUB:
            out.append({
                "id": "oversubscription", "severity": "medium", "subject": r.id,
                "title": f"{r.id} is oversubscribed {o}:1 (limit {MAX_OVERSUB:g}:1)",
                "evidence": f"{r.hosts} hosts x {r.host_gbps} Gb/s into {r.uplinks} x 100 Gb/s "
                            f"uplinks."})
    bad = stuck_hosts(burnin)
    if bad:
        out.append({
            "id": "stuck-burnin", "severity": "medium", "subject": bad[0].rack,
            "title": f"{len(bad)} hosts stuck in burn-in in {bad[0].rack}",
            "evidence": "; ".join(f"{b.host}: {b.days} days, {b.fails} failures" for b in bad)
                        + f" (stuck means over {STUCK_DAYS} days and {STUCK_FAILS}+ failures)."})
    return out
