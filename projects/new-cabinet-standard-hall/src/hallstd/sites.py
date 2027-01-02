"""Four made-up sites at different points take revision 8 or keep an exception to it."""

import math
from datetime import date, timedelta

from . import calc, hall

TODAY = date(2027, 1, 4)
OUTDOOR_C = {"north": 26, "east": 30, "south": 32, "west": 41}
NAMES = {"north": "North", "east": "East", "south": "South", "west": "West"}
STATE = {
    "north": "Nothing ordered yet.",
    "east": "Generators and transformers ordered, not built yet.",
    "south": "Power units, generators and transformers delivered. Floor poured.",
    "west": "In service on revision 7 with today's cabinets.",
}
DELIVERED = ("ups", "generator", "transformer", "floor")
# Made-up lead times in weeks by size, and the day East needs each delivery.
LEAD_WEEKS = {
    "generator": {1500: 54, 1800: 58, 2000: 72, 2500: 84, 3000: 96},
    "transformer": {2500: 70, 3150: 80, 4000: 96, 5000: 110},
}
EAST_NEEDS = {"generator": date(2027, 11, 1), "transformer": date(2027, 10, 4)}


def water(site, cab):
    warm = OUTDOOR_C[site] + hall.APPROACH_C
    return {"free_c": warm, "chiller": warm > cab["max_water_c"]}


def east_orders(sizes):
    orders = []
    for key, need in EAST_NEEDS.items():
        if sizes[key] == hall.REV7[key]:
            continue
        lead = LEAD_WEEKS[key][sizes[key]]
        arrives = TODAY + timedelta(weeks=lead)
        orders.append({"type": key, "count": hall.COUNT[key], "old": hall.REV7[key], "new": sizes[key],
                       "lead_weeks": lead, "needed": need.isoformat(), "arrives": arrives.isoformat(),
                       "weeks_late": max(0, math.ceil((arrives - need).days / 7))})
    return orders


def south(cab, study):
    fixed = {k: hall.REV7[k] for k in DELIVERED}
    if all(study["sizes"][k] == hall.REV7[k] for k in DELIVERED) and study["cabinets"] == 48:
        return {"kind": "takes", "cabinets": 48, "sizes": study["sizes"], "stopped_by": [],
                "floor_aside": None}
    n = calc.fits(cab, fixed)
    floor_stops = cab["kg"] > hall.REV7["floor"]
    if floor_stops:
        stopped_by = ["floor"]
    else:
        stopped_by = calc.size_hall(cab, n + 1, fixed)["none"] if n < 48 else []
    free = {k: v for k, v in fixed.items() if k != "floor"}
    # With revision 8's cooling its larger pumps and fans hang on the delivered power units.
    new_cooling = free | {k: study["sizes"][k] for k in ("cdu", "air")}
    aside = {"kept_cooling": calc.fits(cab, free), "new_cooling": calc.fits(cab, new_cooling)}
    sizes = calc.size_hall(cab, n, fixed)["installed"] if n else dict(hall.REV7)
    return {"kind": "exception", "cabinets": n, "sizes": sizes, "stopped_by": stopped_by,
            "floor_aside": aside}


def lines(cab, study=None):
    study = study or calc.study(cab)
    takes = {"kind": "takes", "cabinets": study["cabinets"], "sizes": study["sizes"]}
    out = {
        "north": takes | {"orders": []},
        "east": takes | {"orders": east_orders(study["sizes"])},
        "south": south(cab, study) | {"orders": []},
        "west": {"kind": "exception", "cabinets": 48, "sizes": dict(hall.REV7), "orders": []},
    }
    for site, line in out.items():
        line |= {"site": NAMES[site], "state": STATE[site], "outdoor_c": OUTDOOR_C[site]}
        line |= water(site, cab)
    return out
