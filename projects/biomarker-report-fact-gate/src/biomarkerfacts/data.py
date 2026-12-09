"""Synthetic members and biomarker panels. No real person or lab result is used."""
from __future__ import annotations

from typing import Any

# key: (display name, unit, low, high)
MARKERS: dict[str, tuple[str, str, float, float]] = {
    "apob": ("ApoB", "mg/dL", 40, 90),
    "ldl": ("LDL cholesterol", "mg/dL", 0, 100),
    "hba1c": ("HbA1c", "%", 4.0, 5.6),
    "glucose": ("Fasting glucose", "mg/dL", 70, 99),
    "hscrp": ("hs-CRP", "mg/L", 0, 3),
    "ferritin": ("Ferritin", "ng/mL", 30, 300),
    "vitd": ("Vitamin D", "ng/mL", 30, 100),
    "tsh": ("TSH", "mIU/L", 0.4, 4.0),
    "alt": ("ALT", "U/L", 7, 40),
    "homocysteine": ("Homocysteine", "umol/L", 5, 15),
    "egfr": ("eGFR", "mL/min", 90, 130),
    "trig": ("Triglycerides", "mg/dL", 0, 150),
}

# member -> {marker: (value, value at the previous draw)}
_RAW: dict[str, dict[str, tuple[float, float]]] = {
    "m1": {"apob": (112, 104), "ldl": (142, 131), "hba1c": (5.5, 5.3), "glucose": (94, 97), "hscrp": (1.2, 1.9),
           "ferritin": (140, 150), "vitd": (41, 36), "tsh": (2.1, 2.4), "alt": (28, 31), "homocysteine": (9.8, 10.4),
           "egfr": (104, 106), "trig": (110, 125)},
    "m2": {"apob": (78, 85), "ldl": (96, 109), "hba1c": (5.9, 5.7), "glucose": (108, 101), "hscrp": (4.6, 2.2),
           "ferritin": (210, 190), "vitd": (24, 28), "tsh": (1.8, 1.7), "alt": (52, 44), "homocysteine": (11.2, 11.9),
           "egfr": (99, 101), "trig": (176, 160)},
    "m3": {"apob": (66, 70), "ldl": (74, 80), "hba1c": (5.1, 5.2), "glucose": (82, 85), "hscrp": (0.6, 0.9),
           "ferritin": (22, 31), "vitd": (58, 52), "tsh": (4.6, 3.9), "alt": (19, 22), "homocysteine": (7.4, 7.9),
           "egfr": (112, 110), "trig": (72, 80)},
    "m4": {"apob": (88, 79), "ldl": (99, 92), "hba1c": (5.4, 5.4), "glucose": (99, 92), "hscrp": (2.9, 2.1),
           "ferritin": (320, 290), "vitd": (31, 27), "tsh": (3.9, 3.2), "alt": (41, 35), "homocysteine": (14.6, 12.1),
           "egfr": (91, 95), "trig": (149, 138)},
    "m5": {"apob": (58, 61), "ldl": (62, 70), "hba1c": (5.0, 5.1), "glucose": (79, 83), "hscrp": (0.4, 0.5),
           "ferritin": (96, 88), "vitd": (47, 44), "tsh": (1.4, 1.5), "alt": (16, 18), "homocysteine": (6.9, 7.2),
           "egfr": (118, 117), "trig": (64, 70)},
}

NEAR_EDGE = 0.06


def status(key: str, value: float) -> str:
    _, _, lo, hi = MARKERS[key]
    if value > hi:
        return "high"
    if value < lo:
        return "low"
    margin = (hi - lo) * NEAR_EDGE
    if value >= hi - margin:
        return "near_high"
    if value <= lo + margin and lo > 0:
        return "near_low"
    return "in_range"


def members() -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for mid, rows in _RAW.items():
        panel = {}
        for k, (v, prior) in rows.items():
            name, unit, lo, hi = MARKERS[k]
            panel[k] = {"key": k, "name": name, "unit": unit, "low": lo, "high": hi, "value": v, "prior": prior,
                        "status": status(k, v)}
        out[mid] = {"id": mid, "label": f"Member {mid[1]}", "panel": panel}
    return out
