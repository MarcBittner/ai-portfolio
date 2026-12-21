import math
import re

from .data import DESIGN_DETAILS, INTERVIEWS, THEMES

HOURS = re.compile(r"(\d+(?:\.\d+)?)\s+hours?")


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def extract(interviews):
    found = {}
    for iv in interviews:
        for s in sentences(iv["notes"]):
            low = s.lower()
            for key, th in THEMES.items():
                if any(w in low for w in th["words"]):
                    rec = found.setdefault(key, {"interviews": set(), "quotes": [], "hours": []})
                    rec["interviews"].add(iv["id"])
                    rec["quotes"].append({"interview": iv["id"], "text": s})
                    rec["hours"] += [float(h) for h in HOURS.findall(low)]
    total = max(len(interviews), 1)
    out = []
    for key, rec in found.items():
        th = THEMES[key]
        hours = math.fsum(rec["hours"]) / len(rec["hours"]) if rec["hours"] else 2.0
        out.append({"key": key, "name": th["name"], "share": round(len(rec["interviews"]) / total, 2),
                    "mentions": len(rec["interviews"]), "hours_week": round(hours, 1), "quotes": rec["quotes"][:4],
                    "build_days": th["build_days"], "ai_cost": th["ai_cost"], "next_question": th["probe"]})
    return sorted(out, key=lambda p: (-p["share"], -p["hours_week"]))


def score(problem, adopters=150, price=29.0, rate=90.0, day_cost=600.0, uses_per_month=60):
    th = THEMES[problem["key"]]
    value = problem["hours_week"] * 4.3 * rate * 0.5
    revenue = adopters * price
    ai = adopters * uses_per_month * th["ai_cost"]
    support = adopters * 2.0
    margin = revenue - ai - support
    build = th["build_days"] * day_cost
    payback = build / margin if margin > 0 else None
    price_ratio = price / value if value else 1.0
    reasons = []
    if price_ratio > 0.25:
        reasons.append("price is above a quarter of the time it saves a practitioner")
    if payback is None or payback > 3:
        reasons.append("build cost is not recovered inside three months")
    if problem["share"] < 0.34:
        reasons.append("fewer than a third of the practitioners we spoke to raised it")
    if not reasons and problem["share"] >= 0.66:
        verdict = "build"
    elif problem["share"] >= 0.34 and (payback is not None and payback <= 6) and price_ratio <= 0.4:
        verdict = "probe"
    else:
        verdict = "skip"
    return {"key": problem["key"], "verdict": verdict, "value_per_month": round(value, 2), "price_ratio": round(price_ratio, 3),
            "monthly_margin": round(margin, 2), "ai_cost_month": round(ai, 2), "build_cost": build,
            "payback_months": None if payback is None else round(payback, 2), "reasons": reasons}


def brief(key, verdict):
    th = THEMES[key]
    days = 5 if verdict == "build" else 2
    return {"key": key, "name": th["name"], "verdict": verdict, "timebox_days": days,
            "first_slice": th["slice"] if verdict != "skip" else "Nothing is built. Re-interview two more practitioners first.",
            "design_details": DESIGN_DETAILS if verdict != "skip" else [], "learn": th["learn"], "stop_if": th["kill"],
            "next_question": th["probe"]}


def interviews():
    return INTERVIEWS
