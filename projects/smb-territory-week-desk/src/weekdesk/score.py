"""Where the next selling hour is worth most. All weights are stated assumptions, not measured rates."""

from __future__ import annotations

from .data import PRODUCTS, best_product

BASE = {"Prospect": 0.05, "Qualified": 0.15, "Discovery done": 0.30, "Proposal": 0.50, "Negotiation": 0.70}
HOURS = {"Prospect": 3, "Qualified": 4, "Discovery done": 5, "Proposal": 3, "Negotiation": 2}
BOOST = {"phishing incident last month": 0.10, "current vendor renews soon": 0.08, "added seats this quarter": 0.05,
         "staff moved to remote work": 0.04, "moved key work into web apps": 0.04}
STALE_DAYS = 30


def score(a: dict) -> dict:
    owned = a.get("owned") or []
    free = [p for p in PRODUCTS if p not in owned]
    product = best_product(a.get("signal", ""), free)
    value = a["amount"] or a["seats"] * PRODUCTS[product]
    chance = BASE[a["stage"]]
    why = [f"{a['stage']}: starts at {chance:.0%}"]

    def add(points: float, reason: str) -> None:
        nonlocal chance
        chance += points
        why.append(f"{reason}: {points * 100:+.0f} points")

    if a.get("signal") in BOOST:
        add(BOOST[a["signal"]], a["signal"])
    if owned:
        add(0.10, "already a customer")
    if a.get("partner"):
        add(0.05, f"{a['partner']} is in")
    if a["stage"] != "Prospect" and a["last_touch_days"] > STALE_DAYS:
        add(-0.10, f"no contact for {a['last_touch_days']} days")
    chance = round(min(0.9, max(0.02, chance)), 2)
    weight = 1.15 if owned else 1.10 if a.get("partner") else 1.0
    hours = max(1, HOURS[a["stage"]] - (1 if a.get("partner") else 0))
    expected = value * chance
    return {**a, "product": product, "value": value, "chance": chance, "weight": weight, "hours": hours,
            "expected": round(expected), "per_hour": round(expected * weight / hours), "why": why}


def take(ranked: list[dict], hours: int) -> list[dict]:
    left, out = hours, []
    for a in ranked:
        if a["hours"] <= left:
            out.append(a)
            left -= a["hours"]
    return out


def plan(rows: list[dict], hours: int) -> dict:
    scored = [score(a) for a in rows]
    best = take(sorted(scored, key=lambda a: (-a["per_hour"], a["account"])), hours)
    biggest = take(sorted(scored, key=lambda a: (-a["value"], a["account"])), hours)

    def total(chosen: list[dict]) -> dict:
        return {"accounts": len(chosen), "hours": sum(a["hours"] for a in chosen), "expected": sum(a["expected"] for a in chosen)}

    return {"picked": best, "total": total(best), "biggest_first": total(biggest), "ranked_from": len(scored)}


def flags(a: dict) -> list[str]:
    out = []
    if a["close_in_days"] is not None and a["close_in_days"] < 0:
        out.append("close date has passed")
    if not a["next_step"]:
        out.append("no next step")
    if a["last_touch_days"] > STALE_DAYS:
        out.append(f"no contact for {a['last_touch_days']} days")
    return out


def forecast(rows: list[dict], quarter: dict, clean_only: bool) -> dict:
    opps = [a for a in rows if a["stage"] != "Prospect"]
    flagged = [{**a, "flags": f} for a in opps if (f := flags(a))]
    bad = {a["id"] for a in flagged}
    counted = [a for a in opps if not (clean_only and a["id"] in bad)]
    inside = [a for a in counted if a["close_in_days"] is not None and a["close_in_days"] <= quarter["days_left"]]
    gap = max(0, quarter["quota"] - quarter["closed"])
    pipeline = sum(a["amount"] for a in inside)
    partners: dict[str, dict] = {}
    for a in opps:
        p = partners.setdefault(a["partner"] or "Direct (no partner)", {"deals": 0, "open": 0, "flagged": 0})
        p["deals"] += 1
        p["open"] += a["amount"]
        p["flagged"] += a["id"] in bad
    return {
        **quarter, "gap": gap, "deals_in_quarter": len(inside), "pipeline": round(pipeline),
        "coverage": round(pipeline / gap, 1) if gap else None,
        "weighted": round(sum(score(a)["expected"] for a in inside)),
        "commit": round(sum(a["amount"] for a in inside if a["stage"] == "Negotiation")),
        "best_case": round(sum(a["amount"] for a in inside if a["stage"] in ("Proposal", "Negotiation"))),
        "flagged_count": len(flagged), "open_count": len(opps),
        "flagged": sorted(flagged, key=lambda a: -a["amount"]),
        "partners": [{"partner": k, **v, "open": round(v["open"])} for k, v in sorted(partners.items(), key=lambda kv: -kv[1]["open"])],
    }
