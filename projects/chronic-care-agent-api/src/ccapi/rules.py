from __future__ import annotations

from .models import Flag, Reading


def latest(readings: list[Reading], kind: str) -> Reading | None:
    rows = [r for r in readings if r.kind == kind]
    return max(rows, key=lambda r: r.taken) if rows else None


def evaluate(readings: list[Reading]) -> list[Flag]:
    flags: list[Flag] = []
    if (g := latest(readings, "glucose")) and g.value < 70:
        flags.append(Flag(code="hypoglycemia", severity="urgent", detail=f"glucose {g.value:g} mg/dL on {g.taken}"))
    elif g and g.value > 300:
        flags.append(Flag(code="hyperglycemia", severity="urgent", detail=f"glucose {g.value:g} mg/dL on {g.taken}"))
    elif g and g.value > 180:
        flags.append(Flag(code="glucose_high", severity="routine", detail=f"glucose {g.value:g} mg/dL on {g.taken}"))
    if (a := latest(readings, "hba1c")) and a.value >= 9.0:
        flags.append(Flag(code="hba1c_off_target", severity="routine", detail=f"HbA1c {a.value:g}% on {a.taken}"))
    if (b := latest(readings, "systolic_bp")) and b.value >= 160:
        flags.append(Flag(code="bp_high", severity="urgent", detail=f"systolic {b.value:g} mmHg on {b.taken}"))
    return flags
