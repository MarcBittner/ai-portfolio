"""Credit requests: reading them from CSV, checking them, and the facts the rules look at."""
import csv
import io
import math
import re
from datetime import date

from .engine import OUTCOMES

PLANS = ["starter", "team", "enterprise"]
ITEMS = ["software", "hardware", "shipping", "gift card"]
COLUMNS = ["id", "requested_on", "customer", "plan", "customer_months", "unpaid_invoices", "order_id", "item",
           "ordered_on", "delivered_on", "amount", "decided"]
MAX_ROWS = 400
# What a rule may look at, and the kind of value it holds.
FIELDS = {"amount": "money", "plan": PLANS, "item": ITEMS, "customer_months": "number", "unpaid_invoices": "number",
          "days_since_order": "days", "days_since_delivery": "days", "days_since_last_credit": "days",
          "earlier_on_order": "number"}


class BadRequest(ValueError):
    pass


def number(text, name: str, whole: bool = False, top: float = 1_000_000) -> float:
    try:
        value = float(str(text).strip().replace(",", "").removeprefix("$"))
    except ValueError:
        raise BadRequest(f'{name}: "{str(text)[:30]}" is not a number') from None
    if not math.isfinite(value) or value < 0 or value > top:
        raise BadRequest(f"{name} must be between 0 and {top:,.0f}")
    if whole and value != int(value):
        raise BadRequest(f"{name} must be a whole number")
    return int(value) if value == int(value) else round(value, 2)


def day(text, name: str) -> str:
    try:
        return date.fromisoformat(str(text).strip()).isoformat()
    except ValueError:
        raise BadRequest(f'{name}: "{str(text)[:30]}" is not a date like 2026-11-03') from None


def choice(text, name: str, allowed: list[str]) -> str:
    value = str(text).strip().lower()
    if value not in allowed:
        raise BadRequest(f'{name}: "{str(text)[:30]}" is not one of {", ".join(allowed)}')
    return value


def short(text, name: str) -> str:
    value = " ".join(str(text or "").split())
    if not value or len(value) > 60 or not value.isprintable():
        raise BadRequest(f"{name} must have 1 to 60 characters")
    return value


def clean(raw: dict) -> dict:
    """One checked request, without the facts that depend on earlier requests."""
    row = {"id": short(raw.get("id"), "id"), "requested_on": day(raw.get("requested_on"), "requested_on"),
           "customer": short(raw.get("customer"), "customer"), "plan": choice(raw.get("plan"), "plan", PLANS),
           "customer_months": number(raw.get("customer_months"), "customer_months", True, 1200),
           "unpaid_invoices": number(raw.get("unpaid_invoices"), "unpaid_invoices", True, 1000),
           "order_id": short(raw.get("order_id"), "order_id"), "item": choice(raw.get("item"), "item", ITEMS),
           "ordered_on": day(raw.get("ordered_on"), "ordered_on"),
           "delivered_on": day(raw.get("delivered_on"), "delivered_on"), "amount": number(raw.get("amount"), "amount")}
    if not row["ordered_on"] <= row["delivered_on"] <= row["requested_on"]:
        raise BadRequest("dates must run ordered_on, delivered_on, requested_on")
    if row["amount"] == 0:
        raise BadRequest("amount must be more than 0")
    decided = str(raw.get("decided") or "").strip().lower().replace(" ", "_")
    row["decided"] = choice(decided, "decided", ["", *OUTCOMES])
    return row


def add_facts(row: dict, earlier: list[dict]) -> dict:
    """Ages in days, and what the same customer and the same order asked for before."""
    def days(since: str) -> int:
        return (date.fromisoformat(row["requested_on"]) - date.fromisoformat(since)).days

    before = [r for r in earlier if r["requested_on"] <= row["requested_on"]]
    last = max((r["requested_on"] for r in before if r["customer"].lower() == row["customer"].lower()), default=None)
    return row | {"days_since_order": days(row["ordered_on"]), "days_since_delivery": days(row["delivered_on"]),
                  "days_since_last_credit": None if last is None else days(last),
                  "earlier_on_order": sum(r["order_id"].lower() == row["order_id"].lower() for r in before)}


def read_csv(text: str) -> list[dict]:
    table = csv.DictReader(io.StringIO(text.strip().lstrip("\ufeff")), skipinitialspace=True)
    missing = [c for c in COLUMNS if c not in (table.fieldnames or []) and c != "decided"]
    if missing:
        raise BadRequest(f"The first line must name the columns. Missing: {', '.join(missing)}")
    rows, seen = [], set()
    try:
        for n, raw in enumerate(table, 2):
            if None in raw:
                raise BadRequest(f"Line {n}: more values than columns")
            try:
                row = clean(raw)
            except BadRequest as e:
                raise BadRequest(f"Line {n}: {e}") from None
            if row["id"].lower() in seen:
                raise BadRequest(f'Line {n}: the id "{row["id"]}" is there twice')
            seen.add(row["id"].lower())
            rows.append(row)
            if len(rows) > MAX_ROWS:
                raise BadRequest(f"At most {MAX_ROWS} requests at a time")
    except csv.Error as e:
        raise BadRequest(f"This is not readable CSV: {e}") from None
    if not rows:
        raise BadRequest("There is no request below the column names")
    rows.sort(key=lambda r: r["requested_on"])
    return [add_facts(r, rows[:i]) for i, r in enumerate(rows)]


def write_csv(rows: list[dict]) -> str:
    out = io.StringIO()
    w = csv.DictWriter(out, COLUMNS, extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


def label(test: list) -> str:
    """A rule's test in plain words. Written by code, so a model cannot describe a rule as something else."""
    name, op, v = test
    if name in ("plan", "item"):
        return f"{v}" if op == "==" else f"not {v}"
    if name == "amount":
        return {"<=": f"${v:,} or less", "<": f"less than ${v:,}", ">=": f"${v:,} or more", ">": f"more than ${v:,}",
                "==": f"exactly ${v:,}", "!=": f"not ${v:,}"}[op]
    if name == "unpaid_invoices" and (op, v) in (("==", 0), ("<=", 0), ("<", 1)):
        return "no unpaid invoice"
    if name == "unpaid_invoices" and (op, v) in ((">=", 1), (">", 0), ("!=", 0)):
        return "an unpaid invoice"
    if name == "earlier_on_order" and (op, v) in ((">=", 1), (">", 0), ("!=", 0)):
        return "the same order had a credit request before"
    amount = {"<=": f"{v} or fewer", "<": f"fewer than {v}", ">=": f"{v} or more", ">": f"more than {v}",
              "==": f"exactly {v}", "!=": f"not {v}"}[op]
    return {"customer_months": f"customer for {amount} months", "unpaid_invoices": f"{amount} unpaid invoices",
            "earlier_on_order": f"{amount} earlier requests on the order",
            "days_since_order": f"ordered {amount} days ago", "days_since_delivery": f"delivered {amount} days ago",
            "days_since_last_credit": f"the customer's last request was {amount} days ago"}[name]


def describe(tests: list) -> str:
    return " and ".join(label(t) for t in tests)


def key_of(tests: list) -> str:
    return "&".join(re.sub(r"\s+", "_", f"{f}{op}{v}") for f, op, v in tests)
