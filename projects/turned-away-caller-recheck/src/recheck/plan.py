"""Puts the call backs into working days, the most urgent first."""
from datetime import date, timedelta

MAX_PER_DAY = 50


def _workday(d: date) -> date:
    while d.weekday() > 4:
        d += timedelta(days=1)
    return d


def _slots(rows: list[dict], as_of: date, per_day: int, prep_days: int) -> list[dict]:
    day, used, out = _workday(as_of), 0, []
    for r in sorted(rows, key=lambda r: (not r.get("due_now"), r["due"] or "9999", r["id"])):
        if used == per_day:
            day, used = _workday(day + timedelta(days=1)), 0
        used += 1
        if not r["due"]:  # a person wants this call although no deadline is open: it goes last and cannot be late
            out.append({"id": r["id"], "day": day.isoformat(), "last_safe": None, "late": False, "lost": False})
            continue
        deadline = date.fromisoformat(r["due"])
        # When the preparation time is already gone, the first working day is the best anybody can do.
        safe = as_of if r.get("due_now") else max(deadline - timedelta(days=prep_days), as_of)
        safe = max(safe, _workday(as_of))
        out.append({"id": r["id"], "day": day.isoformat(), "last_safe": safe.isoformat(), "late": day > safe,
                    "lost": day > deadline})
    return out


def make_plan(rows: list[dict], as_of: date, per_day: int, prep_days: int) -> dict:
    needed = next((n for n in range(1, MAX_PER_DAY + 1)
                   if not any(s["late"] for s in _slots(rows, as_of, n, prep_days))), None)
    return {"slots": _slots(rows, as_of, per_day, prep_days), "needed": needed if rows else 0}
