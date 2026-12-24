"""Data contracts: each delivered row is accepted, or set aside with the reason."""
import json
from datetime import date, datetime
from pathlib import Path

DIR = Path(__file__).parent / "contracts"


def load(source: str, version: int = 1) -> dict:
    return json.loads((DIR / f"{source}.v{version}.json").read_text())


def _check(value, rule: dict, arrived: datetime):
    if value is None or value == "":
        return value, "is missing"
    if "map" in rule:
        value = rule["map"].get(value, value)
    kind = rule["type"]
    if kind == "number":
        if rule.get("convert") == "money" and isinstance(value, str):
            value = value.replace("$", "").replace(",", "")
        try:
            number = float(value)
        except ValueError:
            return value, f"is not a number: {value!r}"
        if not rule.get("min", number) <= number <= rule.get("max", number):
            return value, f"is outside {rule['min']} to {rule['max']}: {value}"
        return number, None
    if kind in ("date", "timestamp"):
        try:
            parsed = (date if kind == "date" else datetime).fromisoformat(value)
        except ValueError:
            return value, f"is not a {kind}: {value!r}"
        if rule.get("not_after") == "arrival" and parsed > arrived:
            return value, f"is later than the time it arrived: {value}"
    if "enum" in rule and value not in rule["enum"]:
        return value, f"has a value the contract does not list: {value!r}"
    return value, None


def apply(contract: dict, rows: list[dict], arrived: datetime, seen: set) -> tuple[list[dict], list[dict]]:
    """Split rows into accepted and quarantined. `seen` holds keys already loaded, so a resend adds nothing."""
    accepted, rejected = [], []
    key = contract["key"]
    extra_ok = set(contract["fields"])
    for row in rows:
        clean, problems = {}, []
        for name, rule in contract["fields"].items():
            clean[name], problem = _check(row.get(name), rule, arrived)
            if problem:
                problems.append(f"{name} {problem}")
        problems += [f"unexpected field {name}" for name in sorted(set(row) - extra_ok)]
        if problems:
            rejected.append({"source": contract["source"], "key": row.get(key), "reasons": problems})
        elif clean[key] not in seen:
            seen.add(clean[key])
            accepted.append(clean)
    return accepted, rejected
