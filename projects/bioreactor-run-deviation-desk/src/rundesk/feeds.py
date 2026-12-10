"""Synthetic fed-batch runs seen by two systems that disagree on ids, clocks and units."""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

HOURS = 241
LAB_EVERY_H = 12
LAB_UTC_OFFSET_H = -8
START = datetime(2026, 3, 2, 16, 0, tzinfo=UTC)

# run number -> (fault, hour it starts)
HISTORY = {2001: None, 2002: None, 2003: None, 2004: None, 2005: None, 2006: None,
           2007: ("agitation_drop", 70), 2008: ("jacket_control_fault", 130), 2009: ("feed_not_delivered", 96)}
LIVE = {2041: ("agitation_drop", 90), 2042: ("jacket_control_fault", 55), 2043: ("feed_not_delivered", 120),
        2044: ("probe_fault", 150), 2045: None}


@dataclass(frozen=True)
class Feeds:
    controller: list[dict]
    lab: list[dict]


def run_id(n: int) -> str:
    return f"R{n}"


def generate(n: int, fault: tuple[str, int] | None) -> Feeds:
    rng = random.Random(n)
    kind, at = fault or (None, 10**6)
    start = START + timedelta(days=(n - 2000) * 3)
    controller, lab = [], []
    for h in range(HOURS):
        temp = 37.0 + rng.gauss(0, 0.07)
        ph = 7.05 + rng.gauss(0, 0.025)
        do = 48 - 6 * min(h / 120, 1) + rng.gauss(0, 1.6)
        agit = 180 + rng.gauss(0, 1.5)
        if kind == "agitation_drop" and at <= h < at + 14:
            agit = 95 + rng.gauss(0, 3)
            do = 19 + rng.gauss(0, 2)
        if kind == "jacket_control_fault" and at <= h < at + 9:
            temp = 38.3 + rng.gauss(0, 0.1)
        if kind == "probe_fault" and at <= h < at + 30:
            ph = 7.04
        controller.append({
            "row": f"BR-{n}-{h:03d}", "batch": f"BR3-{run_id(n)}",
            "ts_utc": (start + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%MZ"),
            "TEMP_PV": round(temp, 2), "PH_PV": round(ph, 2), "DO_PV": round(do, 1), "AGIT_PV": round(agit),
        })
    for i, h in enumerate(range(0, HOURS, LAB_EVERY_H)):
        glucose = 4.2 + rng.gauss(0, 0.35)
        lactate = 1.1 + rng.gauss(0, 0.12)
        if kind == "feed_not_delivered" and at <= h < at + 40:
            glucose = 0.6 + rng.gauss(0, 0.08)
        drawn = start + timedelta(hours=h + LAB_UTC_OFFSET_H, minutes=rng.randint(2, 40))
        lab.append({
            "row": f"LAB-{n}-{i:02d}", "sample_id": f"r-{n} / S{i:02d}",
            "drawn_local": drawn.strftime("%m/%d/%Y %H:%M"),
            "Gluc (mg/dL)": round(glucose * 100), "Lac (mg/dL)": round(lactate * 100),
        })
    if n == 2043:
        lab.append({"row": f"LAB-{n}-99", "sample_id": "r-20?3 / smudged label", "drawn_local": lab[-1]["drawn_local"],
                    "Gluc (mg/dL)": 55, "Lac (mg/dL)": 130})
    return Feeds(controller, lab)
