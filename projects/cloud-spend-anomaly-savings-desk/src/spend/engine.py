"""Budgets, forecast, anomaly detection and the follow-up/savings state. All money math is here, never in the model."""

from __future__ import annotations

import math
import statistics
from collections import defaultdict
from datetime import date, timedelta

from . import data

WARN_AT = 0.9
BASELINE_DAYS = 14
SIGMA = 3.0
MIN_EXCESS = 300.0
ASSIGN_FLOW = {"open": {"assigned"}, "assigned": {"explained", "resolved"}, "explained": {"resolved"}, "resolved": set()}
REC_FLOW = {"proposed": {"accepted", "rejected"}, "accepted": {"implemented", "rejected"}, "implemented": {"verified"}, "verified": set(), "rejected": set()}


class Store:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.rows = data.generate()
        self.budgets = {t: v["budget"] for t, v in data.TEAMS.items()}
        self.followups: dict[str, dict] = {}
        self.recs = default_recs()
        self.proposals: dict[str, dict] = {}
        self.log: list[dict] = []

    def event(self, who: str, what: str) -> None:
        self.log.append({"n": len(self.log) + 1, "who": who, "what": what})


def default_recs() -> dict[str, dict]:
    items = [
        ("R1", "inference-platform", "gpu-h100-hour", "Commit 60 percent of steady GPU hours to a 1-year plan", 9800.0),
        ("R2", "data-lake", "object-standard-gb-month", "Tier objects untouched for 90 days to infrequent access", 4100.0),
        ("R3", "ci-build", "build-runner-hour", "Stop idle runners after 10 minutes", 3300.0),
        ("R4", "web-services", "managed-postgres-hour", "Right-size the two oversized replicas", 1900.0),
    ]
    return {i: {"id": i, "team": t, "sku": s, "action": a, "est_monthly": e, "status": "proposed", "realized": None}
            for i, t, s, a, e in items}


def daily(rows: list[dict], team: str | None = None, sku: str | None = None) -> dict[date, float]:
    out: dict[date, float] = defaultdict(float)
    for r in rows:
        if team and r["SubAccountName"] != team:
            continue
        if sku and r["SkuId"] != sku:
            continue
        out[date.fromisoformat(str(r["ChargePeriodStart"]))] += float(r["BilledCost"])
    return out


def budget_status(store: Store) -> list[dict]:
    month_start = date(data.END.year, data.END.month, 1)
    elapsed = (data.END - month_start).days + 1
    out = []
    for team, limit in store.budgets.items():
        series = daily(store.rows, team)
        mtd = math.fsum(v for d, v in series.items() if d >= month_start)
        recent = [series[data.END - timedelta(days=i)] for i in range(7)]
        run_rate = math.fsum(recent) / 7
        forecast = mtd + run_rate * (data.MONTH_DAYS - elapsed)
        ratio = forecast / limit
        state = "over" if ratio > 1 else "warn" if ratio >= WARN_AT else "ok"
        out.append({"team": team, "budget": limit, "mtd": round(mtd, 2), "forecast": round(forecast, 2),
                    "forecast_pct": round(ratio * 100, 1), "state": state, "owner": data.TEAMS[team]["owner"]})
    return out


def detect(store: Store) -> list[dict]:
    pairs = sorted({(r["SubAccountName"], r["ServiceName"]) for r in store.rows})
    found = []
    for team, service in pairs:
        sub = [r for r in store.rows if r["SubAccountName"] == team and r["ServiceName"] == service]
        series = daily(sub)
        flagged = []
        for i in range(3):
            day = data.END - timedelta(days=i)
            base = [series.get(data.END - timedelta(days=3 + k), 0.0) for k in range(BASELINE_DAYS)]
            mean = statistics.fmean(base)
            sd = max(statistics.pstdev(base), 0.05 * mean)
            if series.get(day, 0.0) > mean + SIGMA * sd:
                flagged.append((day, series[day] - mean))
        excess = math.fsum(e for _, e in flagged)
        if not flagged or excess < MIN_EXCESS:
            continue
        first = min(d for d, _ in flagged)
        window = {d for d, _ in flagged}
        by_sku: dict[str, float] = defaultdict(float)
        for r in sub:
            if date.fromisoformat(str(r["ChargePeriodStart"])) in window:
                by_sku[r["SkuId"]] += float(r["BilledCost"])
        top_sku = max(by_sku, key=lambda s: by_sku[s])
        sku_series = daily(sub, sku=top_sku)
        sku_base = statistics.fmean(sku_series.get(data.END - timedelta(days=3 + k), 0.0) for k in range(BASELINE_DAYS))
        driver_excess = math.fsum(sku_series.get(d, 0.0) - sku_base for d in window)
        found.append({
            "id": f"A-{team}-{service}".lower(), "team": team, "service": service, "since": first.isoformat(),
            "days": len(flagged), "excess": round(excess, 2), "top_sku": top_sku,
            "top_sku_excess": round(driver_excess, 2),
            "top_sku_share": round(100 * driver_excess / excess, 1) if excess else 0.0,
            "baseline_daily": round(statistics.fmean(series.get(data.END - timedelta(days=3 + k), 0.0) for k in range(BASELINE_DAYS)), 2),
            "latest_daily": round(series[data.END], 2), "owner": data.TEAMS[team]["owner"],
        })
    return sorted(found, key=lambda a: -a["excess"])


def with_state(store: Store) -> list[dict]:
    out = []
    for a in detect(store):
        st = store.followups.get(a["id"], {"status": "open", "assignee": None, "cause": None, "note": None})
        out.append({**a, **st})
    return out


def advance_followup(store: Store, aid: str, to: str, **fields: str | None) -> dict:
    ids = {a["id"] for a in detect(store)}
    if aid not in ids:
        raise KeyError(aid)
    cur = store.followups.setdefault(aid, {"status": "open", "assignee": None, "cause": None, "note": None})
    if to not in ASSIGN_FLOW[cur["status"]]:
        raise ValueError(f"cannot move from {cur['status']} to {to}")
    cur["status"] = to
    cur.update({k: v for k, v in fields.items() if v})
    return cur


def advance_rec(store: Store, rid: str, to: str, realized: float | None = None) -> dict:
    rec = store.recs[rid]
    if to not in REC_FLOW[rec["status"]]:
        raise ValueError(f"cannot move from {rec['status']} to {to}")
    if to == "verified":
        if realized is None or realized < 0:
            raise ValueError("verified needs the realized monthly saving")
        rec["realized"] = round(realized, 2)
    rec["status"] = to
    return rec


def savings_summary(store: Store) -> dict:
    recs = list(store.recs.values())
    live = [r for r in recs if r["status"] != "rejected"]
    return {
        "identified": round(math.fsum(r["est_monthly"] for r in live), 2),
        "accepted": round(math.fsum(r["est_monthly"] for r in live if r["status"] in ("accepted", "implemented", "verified")), 2),
        "captured": round(math.fsum(r["realized"] or 0 for r in recs if r["status"] == "verified"), 2),
    }


PRICES = {"gpu-h100-hour": 4.1, "cpu-general-hour": 0.09, "managed-postgres-hour": 0.42, "object-standard-gb-month": 0.023, "internet-egress-gb": 0.09}


def change_check(store: Store, team: str, resources: list[dict]) -> dict:
    status = {b["team"]: b for b in budget_status(store)}
    if team not in status:
        raise KeyError(team)
    lines = []
    for r in resources:
        price = PRICES.get(r["sku"])
        if price is None:
            raise ValueError("no price for " + str(r["sku"]))
        qty = float(r["quantity"])
        if qty < 0:
            raise ValueError("negative quantity")
        hours = float(r.get("hours", 730)) if r["sku"].endswith("-hour") else 1.0
        lines.append({"sku": r["sku"], "quantity": qty, "monthly": round(price * qty * hours, 2)})
    delta = round(math.fsum(line["monthly"] for line in lines), 2)
    b = status[team]
    headroom = round(b["budget"] - b["forecast"], 2)
    verdict = "block" if delta > max(headroom, 0) else "warn" if delta > 0.5 * max(headroom, 0) else "pass"
    return {"team": team, "lines": lines, "monthly_delta": delta, "headroom": headroom, "verdict": verdict}
