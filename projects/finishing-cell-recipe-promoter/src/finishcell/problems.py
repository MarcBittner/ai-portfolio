from __future__ import annotations

import re

CLASSES = [
    ("surface_rough", r"\brough|swirl|\bra\b|gauge reads"),
    ("burn_through", r"through the|burn|sands? through|scrap"),
    ("cycle_time", r"too slow|cycle|waiting on it"),
    ("sensor_drift", r"sensor|drift|jump"),
    ("operator_handover", r"restart|nobody .* knows|training|call the"),
]

NEXT = {
    "surface_rough": "Run the platform recipe and one variant on at least 5 parts and compare Ra to the acceptance limit.",
    "burn_through": "Cut contact force on the edge toolpath and add a force ceiling; verify on 5 parts.",
    "cycle_time": "Time each pass on the floor before changing feed; the bottleneck may be fixture load, not the cell.",
    "sensor_drift": "Log the force reading against a dead weight for one shift before touching any recipe.",
    "operator_handover": "Write a one-page restart card with the day shift and have each operator run it once.",
}


def define(text: str) -> dict:
    low = text.lower()
    cls = next((c for c, rx in CLASSES if re.search(rx, low)), None)
    nums = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*(?:ra|hours|percent|parts|minutes|a week)", low)]
    has_number = bool(nums) or bool(re.search(r"\d", low))
    if re.search(r"whole plant|everything|run better", low) or cls is None:
        return {"class": None, "status": "split_first",
                "next": "Too broad to build against. Ask which part, which defect and what the gauge says today."}
    if not has_number:
        return {"class": cls, "status": "measure_first", "next": "No baseline number yet. Measure one shift before proposing a fix."}
    return {"class": cls, "status": "ready", "baseline": nums[:3], "next": NEXT[cls]}
