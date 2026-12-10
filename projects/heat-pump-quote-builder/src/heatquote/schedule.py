"""Picks the first run of weekdays a qualified crew is free, after permit and equipment lead time."""
from __future__ import annotations

from datetime import date, timedelta

CREWS = {
    "Alder": {"skills": {"ducted", "electrical"}, "busy": {0, 1, 2, 3, 4, 5, 6, 8, 9, 12}},
    "Birch": {"skills": {"ducted", "ductless"}, "busy": {0, 1, 4, 5, 9, 13}},
    "Cedar": {"skills": {"ductless", "electrical", "ducted"}, "busy": {0, 1, 2, 3, 6, 7, 10, 11, 12, 13, 14}},
}
LEAD = {"permit": 5, "ducted": 4, "ductless": 7, "utility": 10}
HORIZON = 60
HOLIDAYS = {(1, 1), (7, 4), (12, 24), (12, 25), (12, 31)}


def weekdays(start: date, n: int) -> list[date]:
    out, d = [], start
    while len(out) < n:
        d += timedelta(days=1)
        if d.weekday() < 5 and (d.month, d.day) not in HOLIDAYS:
            out.append(d)
    return out


def lead_days(q: dict) -> tuple[int, str]:
    waits = {"permit": LEAD["permit"], f"{q['system']} equipment delivery": LEAD[q["system"]]}
    if q["panel_upgrade"]:
        waits["utility sign-off for the panel upgrade"] = LEAD["utility"]
    name = max(waits, key=waits.get)
    return waits[name], f"earliest start is {waits[name]} working days out, set by the {name}"


def propose(q: dict, today: date, taken: set[tuple[str, date]]) -> dict:
    calendar = weekdays(today, HORIZON)
    lead, why_lead = lead_days(q)
    need = {q["system"]} | ({"electrical"} if q["panel_upgrade"] else set())
    n = q["install_days"]
    best, crews = None, []
    for name, crew in CREWS.items():
        lacking = need - crew["skills"]
        if lacking:
            crews.append({"crew": name, "note": f"cannot take it: no {' or '.join(sorted(lacking))} certification"})
            continue
        for i in range(lead, HORIZON - n + 1):
            block = calendar[i : i + n]
            if all(i + k not in crew["busy"] and (name, d) not in taken for k, d in enumerate(block)):
                crews.append({"crew": name, "note": f"first free from {block[0]:%a %b %-d}"})
                if best is None or block[0] < best[1][0]:
                    best = (name, block)
                break
        else:
            crews.append({"crew": name, "note": "no opening in the next 60 working days"})
    return {
        "crew": best[0] if best else None,
        "days": [d.isoformat() for d in best[1]] if best else [],
        "lead": why_lead,
        "crews": crews,
    }


def fulfillment(q: dict, today: date, days: list[date]) -> list[dict]:
    steps = [("Deposit and permit application", weekdays(today, 1)[0]), ("Order equipment", weekdays(today, 2)[1])]
    if q["panel_upgrade"]:
        steps.append(("Utility sign-off for panel upgrade", weekdays(today, LEAD["utility"])[-1]))
    if any(line["id"] == "asbestos" for line in q["lines"]):
        steps.append(("Asbestos test result", weekdays(today, 3)[-1]))
    steps.append((f"Install, {len(days)} days", days[0]))
    steps.append(("City inspection and handover", weekdays(days[-1], 3)[-1]))
    return [{"step": s, "date": d.isoformat()} for s, d in sorted(steps, key=lambda x: x[1])]
