"""Two versions of a toy readmission-risk model. The weights are made up; the failure mode is a real one."""

from __future__ import annotations

import math

UMOL_PER_MGDL = 88.4


def risk(version: str, age: int, creatinine: float, unit: str, prior_admits: int, hba1c: float | None, unit_map: bool = False) -> tuple[float, str]:
    # 1.5 rewrote the feature pipeline and lost the unit conversion that 1.4 had; the site mapping restores it.
    if unit == "umol/L" and (not version.startswith("1.5") or unit_map):
        creatinine = creatinine / UMOL_PER_MGDL
    parts = {
        "age": 0.03 * (age - 62),
        "prior admissions": 0.55 * prior_admits,
        "kidney function": 0.6 * (min(creatinine, 12.0) - 1.0),
    }
    if version.startswith("1.5") and hba1c is not None:
        parts["blood sugar"] = 0.08 * (hba1c - 6.0)
    z = -2.2 + sum(parts.values())
    return 1 / (1 + math.exp(-z)), max(parts, key=parts.get)


# (age, creatinine mg/dL, prior admissions, hba1c): shipped with the release, always in the vendor's units.
GOLDEN = [(44, 0.8, 0, 5.4), (71, 1.1, 2, 6.8), (83, 2.4, 3, 7.9), (58, 0.9, 1, None), (66, 1.6, 0, 6.1), (90, 3.1, 5, 8.4)]


def golden_expected(version: str) -> list[float]:
    return [round(risk(version, a, c, "mg/dL", p, h)[0], 6) for a, c, p, h in GOLDEN]
