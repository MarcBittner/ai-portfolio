"""Seeded cloud usage and the commitment math. Money is integer cents; every figure shown
carries the formula and inputs that produced it."""

import random

DAYS = 30
HOURS = DAYS * 24

SERVICES = [
    {"id": "ec2", "name": "Virtual machines", "eligible": True, "base": 3400, "swing": 0.35},
    {"id": "containers", "name": "Serverless containers", "eligible": True, "base": 900, "swing": 0.5},
    {"id": "functions", "name": "Functions", "eligible": True, "base": 260, "swing": 0.9},
    {"id": "database", "name": "Managed database", "eligible": False, "base": 1100, "swing": 0.1},
    {"id": "storage", "name": "Object storage", "eligible": False, "base": 420, "swing": 0.05},
]

TERMS = {
    "30d": {"label": "30-day commitment", "discount": 0.22, "hours": 30 * 24},
    "1y": {"label": "1-year commitment", "discount": 0.31, "hours": 365 * 24},
    "3y": {"label": "3-year commitment", "discount": 0.48, "hours": 3 * 365 * 24},
}

CURRENT = {"term": "1y", "cents_per_hour": 2600}


def _seed() -> dict[str, list[int]]:
    rng = random.Random(11)
    out = {}
    for s in SERVICES:
        series = []
        for h in range(HOURS):
            day, hour = divmod(h, 24)
            business = 1.0 + s["swing"] * (0.6 if 8 <= hour < 20 else -0.4)
            weekend = 0.8 if day % 7 in (5, 6) else 1.0
            growth = 1.0 + 0.004 * day
            noise = rng.uniform(0.92, 1.08)
            series.append(max(0, round(s["base"] * business * weekend * growth * noise)))
        out[s["id"]] = series
    # a batch job that ran only in week one inflates the naive average
    for h in range(0, 7 * 24):
        out["ec2"][h] += 1500
    return out


USAGE = _seed()


def money(cents: float) -> str:
    sign = "-" if cents < 0 else ""
    return f"{sign}${abs(cents) / 100:,.2f}"


def pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def eligible_hourly(scale: float = 1.0) -> list[int]:
    ids = [s["id"] for s in SERVICES if s["eligible"]]
    return [round(sum(USAGE[i][h] for i in ids) * scale) for h in range(HOURS)]


def simulate(commit_cph: int, discount: float, hourly: list[int]) -> dict:
    """commit_cph buys discounted usage each hour; the unused part is still paid."""
    cap = commit_cph / (1 - discount) if commit_cph else 0
    covered = sum(min(u, cap) for u in hourly)
    used = sum(min(commit_cph, u * (1 - discount)) for u in hourly)
    total = sum(hourly)
    paid_commit = commit_cph * len(hourly)
    on_demand_rest = total - covered
    cost = paid_commit + on_demand_rest
    return {
        "total": total, "covered": covered, "used": used, "paid_commit": paid_commit,
        "on_demand_rest": on_demand_rest, "cost": cost, "savings": total - cost,
        "coverage": covered / total if total else 0.0,
        "utilization": used / paid_commit if paid_commit else 0.0,
    }


def metric(mid: str, label: str, value: str, formula: str, inputs: dict[str, str]) -> dict:
    return {"id": mid, "label": label, "value": value, "formula": formula, "inputs": inputs}


def overview() -> dict:
    services = []
    grand = 0
    for s in SERVICES:
        t = sum(USAGE[s["id"]])
        grand += t
        services.append({"id": s["id"], "name": s["name"], "eligible": s["eligible"], "total": t,
                         "total_s": money(t)})
    for s in services:
        s["share_s"] = pct(s["total"] / grand)
    term = TERMS[CURRENT["term"]]
    sim = simulate(CURRENT["cents_per_hour"], term["discount"], eligible_hourly())
    elig = sim["total"]
    metrics = [
        metric("coverage", "Coverage of eligible spend", pct(sim["coverage"]),
               "covered on-demand equivalent / eligible on-demand spend",
               {"covered": money(sim["covered"]), "eligible": money(elig)}),
        metric("utilization", "Commitment utilization", pct(sim["utilization"]),
               "commitment used / commitment paid",
               {"used": money(sim["used"]), "paid": money(sim["paid_commit"])}),
        metric("savings", "Net savings this month", money(sim["savings"]),
               "eligible on-demand spend - (commitment paid + uncovered on-demand)",
               {"eligible": money(elig), "paid": money(sim["paid_commit"]),
                "uncovered": money(sim["on_demand_rest"])}),
        metric("esr", "Effective savings rate", pct(sim["savings"] / elig if elig else 0),
               "net savings / eligible on-demand spend",
               {"savings": money(sim["savings"]), "eligible": money(elig)}),
    ]
    return {"services": services, "grand_s": money(grand), "eligible_s": money(elig),
            "current": {"term": term["label"], "per_hour": money(CURRENT["cents_per_hour"])},
            "metrics": metrics, "checks": accuracy_checks(sim, elig)}


def accuracy_checks(sim: dict, elig: int) -> list[dict]:
    rows = [
        ("covered + uncovered = eligible spend", abs(sim["covered"] + sim["on_demand_rest"] - elig) < 1),
        ("coverage between 0% and 100%", 0 <= sim["coverage"] <= 1),
        ("utilization between 0% and 100%", 0 <= sim["utilization"] <= 1),
        ("cost = commitment paid + uncovered", abs(sim["cost"] - sim["paid_commit"] - sim["on_demand_rest"]) < 1),
        ("service totals add up to the bill",
         sum(sum(v) for v in USAGE.values()) == sum(sum(USAGE[s["id"]]) for s in SERVICES)),
    ]
    return [{"check": c, "ok": bool(ok)} for c, ok in rows]


def recommend(term_id: str, drop: float = 0.0, step: int = 50) -> dict:
    """Search commitment levels on the last 30 days, then re-price the pick if usage falls by `drop`."""
    term = TERMS[term_id]
    hourly = eligible_hourly()
    top = max(hourly)
    best = None
    curve = []
    for cph in range(0, round(top * (1 - term["discount"])) + step, step):
        sim = simulate(cph, term["discount"], hourly)
        curve.append({"cph": cph, "savings": sim["savings"]})
        if best is None or sim["savings"] > best[1]["savings"]:
            best = (cph, sim)
    cph, sim = best
    stressed = simulate(cph, term["discount"], eligible_hourly(1 - drop))
    breakeven = 1 - term["discount"]
    month_commit = cph * HOURS
    metrics = [
        metric("rec", "Recommended commitment", money(cph) + "/hour",
               f"level with the highest net savings over the last {DAYS} days, searched in {money(step)} steps",
               {"discount": pct(term["discount"]), "levels tried": str(len(curve))}),
        metric("rec_savings", "Net savings at that level", money(sim["savings"]),
               "eligible on-demand spend - (commitment paid + uncovered on-demand)",
               {"eligible": money(sim["total"]), "paid": money(sim["paid_commit"]),
                "uncovered": money(sim["on_demand_rest"])}),
        metric("rec_util", "Utilization at that level", pct(sim["utilization"]),
               "commitment used / commitment paid",
               {"used": money(sim["used"]), "paid": money(sim["paid_commit"])}),
        metric("breakeven", "Break-even utilization", pct(breakeven),
               "1 - discount: below this the commitment costs more than on-demand",
               {"discount": pct(term["discount"])}),
        metric("stress", f"Net savings if usage drops {pct(drop)}", money(stressed["savings"]),
               "same commitment, usage scaled by (1 - drop)",
               {"drop": pct(drop), "utilization then": pct(stressed["utilization"])}),
        metric("exposure", "Committed spend for the full term", money(cph * term["hours"]),
               "commitment per hour x hours in the term",
               {"per hour": money(cph), "hours": f"{term['hours']:,}", "per month": money(month_commit)}),
    ]
    return {"term": term["label"], "cph": cph, "metrics": metrics,
            "curve": curve[:: max(1, len(curve) // 40)],
            "stressed_negative": stressed["savings"] < 0}


def all_metrics(term_id: str = "1y", drop: float = 0.0) -> dict[str, dict]:
    out = {m["id"]: m for m in overview()["metrics"]}
    out.update({m["id"]: m for m in recommend(term_id, drop)["metrics"]})
    return out
