"""What a value means, which chart a result belongs to, and how long patients waited."""
from datetime import datetime
from statistics import median

TARGET_HOURS = 48
GOAL_PERCENT = 90
LEVELS = ["critical", "outside lab range", "outside clinic range", "in range"]


def level(value: float, r: dict) -> str:
    if (r["critical_low"] is not None and value <= r["critical_low"]) or (
            r["critical_high"] is not None and value >= r["critical_high"]):
        return "critical"
    if not r["lab_low"] <= value <= r["lab_high"]:
        return "outside lab range"
    if not r["clinic_low"] <= value <= r["clinic_high"]:
        return "outside clinic range"
    return "in range"


def worst(levels: list[str]) -> str:
    return min(levels, key=LEVELS.index, default="in range")


def match(mrn: str, dob, patients: list[dict]) -> int | None:
    """A chart is matched only when the record number and the date of birth both agree."""
    return next((p["id"] for p in patients if p["mrn"] == mrn and p["dob"] == dob), None)


def status(row: dict) -> str:
    if row["patient_id"] is None:
        return "held"
    if row["told_at"]:
        return "patient told"
    return "ready to tell" if row["signed_at"] else "needs sign-off"


def hours(start: datetime, end: datetime) -> float:
    return (end - start).total_seconds() / 3600


def stats(rows: list[dict], now: datetime) -> dict:
    told = [r for r in rows if r["told_at"]]
    waits = [hours(r["arrived_at"], r["told_at"]) for r in told]
    open_rows = [r for r in rows if not r["told_at"]]
    within = sum(w <= TARGET_HOURS for w in waits)
    # An open result already past the target is a miss now, not only once someone sends it.
    late_open = sum(hours(r["arrived_at"], now) > TARGET_HOURS for r in open_rows)
    counted = len(told) + late_open
    mid = lambda xs: round(median(xs), 1) if xs else 0.0
    return {
        "target_hours": TARGET_HOURS, "goal_percent": GOAL_PERCENT,
        "within_percent": round(100 * within / counted) if counted else 0,
        "median_hours": mid(waits), "told": len(told), "open": len(open_rows), "late_open": late_open,
        "to_sign_off": mid([hours(r["arrived_at"], r["signed_at"]) for r in told]),
        "to_tell": mid([hours(r["signed_at"], r["told_at"]) for r in told]),
    }
