import re
from datetime import date

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$")
BALANCE_JUMP = 10
OWNERS = {"core": "Member services", "bank": "Conversion team"}
FIELDS = ["full_name", "birth_date", "tax_last4", "email", "phone", "balance"]


def _birth_date_ok(value):
    try:
        d = date.fromisoformat(value)
    except ValueError:
        return False
    return date(1900, 1, 1) <= d <= date(2026, 3, 1)


def check(row, previous):
    """First failed rule for a changed row as (rule, field), or None."""
    if row["op"] == "D":
        return None
    if not re.fullmatch(r"\d{4}", row["tax_last4"] or ""):
        return "Tax ID digits are missing or not 4 digits", "tax_last4"
    if not _birth_date_ok(row["birth_date"] or ""):
        return "Birth date is impossible", "birth_date"
    if not EMAIL.match(row["email"] or ""):
        return "Email address is not valid", "email"
    if previous and previous["balance"] and row["balance"] > previous["balance"] * BALANCE_JUMP:
        return f"Balance is over {BALANCE_JUMP} times the last value", "balance"
    return None


def profile(rows):
    total = len(rows)
    return [
        {"column": f, "filled_pct": round(100 * sum(1 for r in rows if r[f] not in (None, "")) / total), "distinct": len({r[f] for r in rows})}
        for f in FIELDS
    ] if total else []
