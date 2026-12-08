"""Ranks open detection work by risk removed per engineer day, and checks the model's leadership brief against the numbers."""

import re

from . import data

EFFORT = {"broken": 1, "noisy": 1, "gap": 3, "blind": 3}
WHY = {"broken": "rule is merged but does not fire", "noisy": "rule fires on normal traffic", "gap": "data is ready, no detection",
       "blind": "telemetry must be onboarded first"}
CAPACITY_DAYS = 20


def plan(rows: list[dict], statuses: dict) -> list[dict]:
    items = []
    for r in rows:
        if r["state"] == "validated":
            continue
        onboard = data.SOURCES[r["source"]][6] if statuses[r["source"]] != "ready" else 0
        days = EFFORT[r["state"]] + onboard
        items.append({"technique": r["technique"], "name": r["name"], "state": r["state"], "why": WHY[r["state"]], "weight": r["weight"],
                      "days": days, "score": round(r["weight"] * 10 / days, 1)})
    items.sort(key=lambda i: (-i["score"], -i["weight"], i["technique"]))
    used = 0
    for i in items:
        used += i["days"]
        i["when"] = "this sprint" if used <= CAPACITY_DAYS else "next"
    return items


def catalog(rows: list[dict], statuses: dict) -> list[dict]:
    out = []
    for sid, (title, domain, _, gb, price, lag, days, _fields) in data.SOURCES.items():
        uses = [r for r in rows if r["source"] == sid]
        out.append({"id": sid, "title": title, "domain": domain, "status": statuses[sid], "gb_day": gb, "usd_month": round(gb * price * 30),
                    "lag_min": lag, "onboard_days": 0 if statuses[sid] == "ready" else days, "techniques": len(uses),
                    "validated": sum(r["state"] == "validated" for r in uses)})
    return out


def facts(summary: dict, items: list[dict]) -> str:
    top = "; ".join(f"{i['technique']} {i['name']} ({i['why']}, effort in days: {i['days']})" for i in items[:3])
    return (f"Validated coverage: {summary['validated']} of {summary['techniques']} techniques, {summary['weighted_pct']} percent weighted by risk. "
            f"Claimed coverage: {summary['claimed']} techniques. Top work: {top or 'none'}.")


def template_brief(summary: dict, items: list[dict]) -> str:
    gap = summary["claimed"] - summary["validated"]
    first = f"{items[0]['technique']} {items[0]['name']}" if items else "tuning"
    return (f"Purple-team replay proves {summary['validated']} of {summary['techniques']} techniques, {summary['weighted_pct']} percent weighted by risk. "
            f"{summary['claimed']} techniques have a rule on paper, so {gap} of those claims did not hold. Next: {first}.")


def check_brief(text: str, source: str) -> list[str]:
    """Every number and technique id in the model's text must appear in the facts."""
    token = r"T\d{4}(?:\.\d{3})?|\d+(?:\.\d+)?"
    allowed = set(re.findall(token, source))
    return sorted({t for t in re.findall(token, text) if t not in allowed})
