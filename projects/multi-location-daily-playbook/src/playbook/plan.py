"""Staffing and order recommendations from a covers forecast. Pure arithmetic."""
from __future__ import annotations

import math

from playbook.data import ITEMS, LOCATIONS, WAGE_CENTS

SAFETY = 1.10
BAND = 0.08


def staffing(loc: str, covers: int) -> dict:
    L = LOCATIONS[loc]
    need = round(covers / L["cplh"], 1)
    sched = L["scheduled"]
    delta = round(sched - need, 1)
    if delta > sched * BAND:
        action, hours = "cut", delta
    elif delta < -sched * BAND:
        action, hours = "add", -delta
    else:
        action, hours = "hold", 0.0
    return {"needed_hours": need, "scheduled_hours": sched, "action": action,
            "hours": round(hours, 1), "cents": round(hours * WAGE_CENTS) if action != "hold" else 0}


def orders(loc: str, covers: int) -> list[dict]:
    out = []
    for key, it in ITEMS.items():
        need = covers * it["per_cover"] * SAFETY
        short = need - LOCATIONS[loc]["on_hand"][key]
        cases = max(0, math.ceil(short / it["case"]))
        out.append({"item": key, "label": it["label"], "unit": it["unit"], "need": round(need, 1),
                    "on_hand": LOCATIONS[loc]["on_hand"][key], "cases": cases,
                    "qty": cases * it["case"]})
    return out


def need_for(item: str, covers: int) -> float:
    return covers * ITEMS[item]["per_cover"]
