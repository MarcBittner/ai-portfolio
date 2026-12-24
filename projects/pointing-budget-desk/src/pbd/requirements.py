"""Requirement flowdown from mission to subsystem, checked against the budgets."""

from . import model

REQUIREMENTS = [
    {"id": "MIS-01", "parent": None, "text": "Track and range a {size} m object in proximity at the chosen range and crossing speed",
     "method": "Demonstration on orbit"},
    {"id": "SYS-01", "parent": "MIS-01", "text": "3 sigma line of sight error stays inside the ranging beam on the object",
     "method": "Analysis, then test"},
    {"id": "SYS-02", "parent": "MIS-01", "text": "Detect the object with signal to noise of at least {snr}",
     "method": "Analysis, then test"},
    {"id": "SYS-03", "parent": "MIS-01", "text": "From cue to stable fine track in 20 s or less", "method": "Test"},
    {"id": "SUB-TRK-01", "parent": "SYS-01", "text": "Tracking loop latency of 10 ms or less", "method": "Test"},
    {"id": "SUB-TRK-02", "parent": "SYS-01", "text": "Jitter left after the steering mirror of 7 urad (1 sigma) or less",
     "method": "Test"},
    {"id": "SUB-STR-01", "parent": "SYS-01", "text": "Thermal drift of the line of sight of 8 urad or less", "method": "Test"},
    {"id": "SUB-RES-01", "parent": "MIS-01", "text": "Payload mass within the interface allocation", "method": "Inspection (weigh)"},
    {"id": "SUB-RES-02", "parent": "MIS-01", "text": "Payload power within the interface allocation", "method": "Test"},
]

LATENCY_LIMIT_MS = 10.0
JITTER_LIMIT_URAD = 7.0
DRIFT_LIMIT_URAD = 8.0
ACQ_LIMIT_S = 20.0
HIL_TESTED = {"SUB-TRK-01", "SUB-TRK-02"}


def check(design: dict, icd: dict, range_km: float, speed_ms: float, hil: bool = False) -> list[dict]:
    budget = model.pointing_budget(design, icd, range_km, speed_ms, hil)
    terms = {t["name"]: t["urad"] for t in budget["terms"]}
    acq = sum(s["seconds"] for s in model.acquisition_timeline(design, icd, range_km))
    res = model.mass_power(design)
    values = {
        "SYS-01": (budget["total_3s"], budget["allowed"], "urad", "max"),
        "SYS-02": (budget["snr"], model.SNR_TRACK_MIN, "", "min"),
        "SYS-03": (acq, ACQ_LIMIT_S, "s", "max"),
        "SUB-TRK-01": (budget["latency_ms"], LATENCY_LIMIT_MS, "ms", "max"),
        "SUB-TRK-02": (terms["Jitter left after the steering mirror"], JITTER_LIMIT_URAD, "urad", "max"),
        "SUB-STR-01": (terms["Thermal drift of the mount"], DRIFT_LIMIT_URAD, "urad", "max"),
        "SUB-RES-01": (res["mass_kg"], icd["mass_kg"], "kg", "max"),
        "SUB-RES-02": (res["power_w"], icd["power_w"], "W", "max"),
    }
    rows = []
    for r in REQUIREMENTS:
        row = dict(r, text=r["text"].format(size=f"{model.OBJECT_SIZE_M:g}", snr=f"{model.SNR_TRACK_MIN:g}"),
                   source="hardware test" if hil and r["id"] in HIL_TESTED else "analysis")
        if r["id"] in values:
            value, limit, unit, kind = values[r["id"]]
            ok = value <= limit + 1e-9 if kind == "max" else value >= limit - 1e-9
            row.update(value=round(value, 1), limit=round(limit, 1), unit=unit, status="PASS" if ok else "FAIL")
        rows.append(row)
    children = {r["id"]: [c for c in rows if c["parent"] == r["id"]] for r in rows}
    top = rows[0]
    top["status"] = "FAIL" if any(c.get("status") == "FAIL" for c in children[top["id"]]) or any(
        c.get("status") == "FAIL" for k in children[top["id"]] for c in children[k["id"]]) else "PASS"
    return rows
