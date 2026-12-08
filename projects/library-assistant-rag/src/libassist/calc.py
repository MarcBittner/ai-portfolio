"""Numbers the assistant states are computed here, never by the model."""

import re

from libassist.kb import FINE_POLICY

_ITEM = re.compile(r"\b(book|magazine|dvd|laptop|paperback)s?\b", re.I)
_DAYS = re.compile(r"\b(\d{1,3})\s*days?\s*(late|overdue)\b", re.I)


def fine(item: str, days_late: int) -> dict:
    per_day, cap = FINE_POLICY[item]
    raw = round(per_day * days_late, 2)
    return {"item": item, "days": days_late, "per_day": per_day, "cap": cap,
            "amount": min(raw, cap), "capped": raw > cap}


def detect_fine(question: str) -> dict | None:
    item, days = _ITEM.search(question), _DAYS.search(question)
    if not (item and days):
        return None
    kind = item.group(1).lower()
    return fine("book" if kind == "paperback" else kind, int(days.group(1)))


def describe(f: dict) -> str:
    base = f"{f['days']} days x {f['per_day']:.2f} = {f['days'] * f['per_day']:.2f}"
    if f["capped"]:
        return (f"The {f['item']} fine is {f['amount']:.2f} "
                f"({base}, limited by the {f['cap']:.2f} cap).")
    return f"The {f['item']} fine is {f['amount']:.2f} ({base})."
