"""Uptime from incident windows (overlaps merged, partial impact weighted) and detection / Support-coordination measures."""

from __future__ import annotations

import math
import statistics

from . import data as d


def _merge(windows: list[tuple[int, int, float]]) -> float:
    """Weighted downtime minutes: where windows overlap the worse impact counts once."""
    if not windows:
        return 0.0
    cuts = sorted({t for s, e, _ in windows for t in (s, e)})
    total = []
    for a, b in zip(cuts, cuts[1:], strict=False):
        w = max((i for s, e, i in windows if s <= a and b <= e), default=0.0)
        total.append(w * (b - a))
    return math.fsum(total)


def services() -> list[dict]:
    out = []
    for name, slo in d.SLO.items():
        inc = [i for i in d.INCIDENTS if i["service"] == name]
        down = _merge([(i["start"], i["start"] + i["minutes"], i["impact"]) for i in inc])
        up = 100 * (1 - down / d.PERIOD_MINUTES)
        budget = (100 - slo) / 100 * d.PERIOD_MINUTES
        left = round(100 * (1 - down / budget)) if budget else 0
        out.append({"service": name, "incidents": len(inc), "downtime_min": round(down, 1), "uptime_pct": round(up, 3), "slo": slo,
                    "budget_left_pct": left, "status": "breached" if up < slo else ("watch" if left < 25 else "ok")})
    return out


def process() -> dict:
    inc = d.INCIDENTS
    by_cust = [i for i in inc if i["detected_by"] == "customer"]
    return {"incidents": len(inc), "customer_detected": len(by_cust), "customer_detected_pct": round(100 * len(by_cust) / len(inc)),
            "median_mttd_min": statistics.median(i["mttd"] for i in inc), "mean_support_lag_min": round(statistics.fmean(i["support_lag"] for i in inc)),
            "support_lag_over_30": [i["id"] for i in inc if i["support_lag"] > 30],
            "customer_downtime_min": round(sum(i["minutes"] * i["impact"] for i in by_cust))}


def incident(iid: str) -> dict | None:
    return next((i for i in d.INCIDENTS if i["id"] == iid), None)


def facts(iid: str) -> list[dict]:
    i = incident(iid)
    if i is None:
        return []
    svc = next(s for s in services() if s["service"] == i["service"])
    out = [f"{i['id']} affected {i['service']} for {i['minutes']} minutes and {round(i['impact'] * 100)} percent of requests; cause: {i['cause']}",
           f"It was found by {'a customer report' if i['detected_by'] == 'customer' else 'monitoring'} after {i['mttd']} minutes",
           f"Support was told {i['support_lag']} minutes after the start",
           f"{i['service']} uptime over 90 days is {svc['uptime_pct']} percent against a {svc['slo']} percent target"]
    return [{"id": f"F{n}", "text": t} for n, t in enumerate(out, 1)]


def template(iid: str) -> str:
    i = incident(iid)
    return (f"Customers of {i['service']} were affected for {i['minutes']} minutes [F1]. The team found it {'from a customer report' if i['detected_by'] == 'customer' else 'through monitoring'} "
            f"after {i['mttd']} minutes [F2]. Support heard {i['support_lag']} minutes in, which is the gap to close [F3].")
