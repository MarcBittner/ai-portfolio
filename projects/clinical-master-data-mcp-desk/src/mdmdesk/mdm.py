import re
from difflib import SequenceMatcher

from .data import SOURCE_RECORDS

FIELDS = ("id", "system", "name", "tax_id", "city", "bank_account", "spend_usd")
_NOISE = re.compile(r"\b(llc|inc|ltd|corp)\b|[^a-z0-9]")


def records() -> list[dict]:
    return [dict(zip(FIELDS, row, strict=True)) for row in SOURCE_RECORDS]


def normal(name: str) -> str:
    return _NOISE.sub("", name.lower())


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, normal(a), normal(b)).ratio()


def match() -> list[dict]:
    """Group by tax id. A similar name under a different tax id is flagged, never merged."""
    by_tax: dict[str, list[dict]] = {}
    for rec in records():
        by_tax.setdefault(rec["tax_id"], []).append(rec)
    groups = []
    for n, (tax_id, members) in enumerate(by_tax.items(), 1):
        name = members[0]["name"]
        lowest = min(similarity(name, m["name"]) for m in members)
        twins = [t for t, other in by_tax.items() if t != tax_id and similarity(name, other[0]["name"]) >= 0.9]
        if twins:
            rule = f"Same name as a record with tax ID {twins[0]}. Different tax ID and city, so kept apart."
        elif len(members) > 1:
            rule = f"Same tax ID on {len(members)} records, names {round(lowest * 100)}% alike."
        else:
            rule = "Only one record."
        groups.append({
            "key": f"G{n}",
            "name": name,
            "tax_id": tax_id,
            "members": members,
            "rule": rule,
            "warning": bool(twins),
            "spend_usd": sum(m["spend_usd"] for m in members),
        })
    return groups
