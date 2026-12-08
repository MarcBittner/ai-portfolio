"""Metering and pricing engine. Pure functions, integer cents."""
from __future__ import annotations

from datetime import date, datetime

from usage_recon.data import DAYS_IN_PERIOD, EVENTS, METRICS, PERIOD, PLANS, TENANTS

P0, P1 = (datetime.fromisoformat(x) for x in PERIOD)


def in_period(ts: str) -> bool:
    return P0 <= datetime.fromisoformat(ts) < P1


def dedupe(events: list[dict]) -> list[dict]:
    seen, out = set(), []
    for e in sorted(events, key=lambda e: e["ts"]):
        k = (e["tenant"], e["key"])
        if k not in seen:
            seen.add(k)
            out.append(e)
    return out


def clean(tenant: str) -> list[dict]:
    return [e for e in dedupe([e for e in EVENTS if e["tenant"] == tenant]) if in_period(e["ts"])]


def raw(tenant: str) -> list[dict]:
    return [e for e in EVENTS if e["tenant"] == tenant]


def usage(events: list[dict]) -> dict[str, int]:
    return {m: sum(e["qty"] for e in events if e["metric"] == m) for m in METRICS}


def segments(tenant: str) -> list[tuple[str, int]]:
    """(plan, days in period) for each plan stretch."""
    plans = TENANTS[tenant]["plans"]
    out = []
    for i, (start, plan) in enumerate(plans):
        s = date.fromisoformat(start)
        e = date.fromisoformat(plans[i + 1][0]) if i + 1 < len(plans) else date(2026, 11, 1)
        out.append((plan, (e - s).days))
    return out


def _share(amount: int, num: int, den: int) -> int:
    return (amount * num * 2 + den) // (2 * den)


def overage(plan: str, metric: str, qty: int) -> int:
    included, rate = PLANS[plan][metric]
    return max(0, qty - included) * rate


def price(tenant: str, events: list[dict], plan_override: str | None = None) -> dict:
    """Base fee is prorated by days on each plan; overage uses the plan in force at period end."""
    segs = [(plan_override, DAYS_IN_PERIOD)] if plan_override else segments(tenant)
    u = usage(events)
    last = segs[-1][0]
    lines = [{"line": f"{p} plan, {d} of {DAYS_IN_PERIOD} days",
              "cents": _share(PLANS[p]["base"], d, DAYS_IN_PERIOD)} for p, d in segs]
    for m in METRICS:
        o = overage(last, m, u[m])
        if o:
            lines.append({"line": f"{m} over allowance", "cents": o})
    return {"usage": u, "lines": lines, "total": sum(x["cents"] for x in lines)}


def expected(tenant: str) -> dict:
    return price(tenant, clean(tenant))


def dollars(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    return f"{sign}${abs(cents) // 100:,}.{abs(cents) % 100:02d}"
