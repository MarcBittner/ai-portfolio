"""Checks each billed line against the people, the devices, the contract rates and the approved work orders."""
from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from .contract import Contract, Review
from .files import error, table

CLAUSE = {
    "left": "Billing stops with the month a person leaves",
    "shared": "Shared mailboxes and service accounts are not billed as people",
    "unknown": "Only listed people, devices and services can be billed",
    "repeat": "One charge a month for each person, device or service",
    "retired": "Billing stops with the month a device is retired",
    "rate": "The contract rate applies",
    "no_order": "Hours are billed only on an approved work order",
    "over_order": "Hours stop at the work order's limit",
}


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), ROUND_HALF_UP)


def audit(invoice_csv: str, people_csv: str, devices_csv: str, contract: Contract, review: Review, accepted: set[str]):
    errors: list[dict] = []
    people = _list("people", people_csv, "email", "kind", "last_day", errors)
    devices = _list("devices", devices_csv, "serial", "managed_by", "retired_on", errors)
    fixed = {k.strip().lower(): v for k, v in contract.rates.fixed.items()}
    known = {"user": people, "device": devices}
    seen: set[tuple[str, str]] = set()
    hours: dict[str, Decimal] = defaultdict(Decimal)
    numbers: set[str] = set()
    findings: list[dict] = []
    invoiced = owed = recurring = Decimal()

    for line, row in table("invoice", invoice_csv, ["line", "kind", "item", "quantity", "unit_price", "ref"], 5000, errors):
        kind, item, key = row["kind"].lower(), row["item"], row["item"].lower()
        if kind not in ("user", "device", "fixed", "hours"):
            errors.append(error("invoice", line, f"kind '{row['kind']}' is not user, device, fixed or hours"))
            continue
        if not (row["line"].isascii() and row["line"].isdigit()) or len(row["line"]) > 9 or row["line"] in numbers:
            errors.append(error("invoice", line, "every line needs its own line number"))
            continue
        numbers.add(row["line"])
        try:
            quantity, price = Decimal(row["quantity"]), Decimal(row["unit_price"])
            if not (0 < quantity <= 100_000 and 0 <= price <= 1_000_000):
                raise ValueError
        except (InvalidOperation, ValueError):
            errors.append(error("invoice", line, "quantity must be above 0 and the price must be a plain number"))
            continue
        billed = money(quantity * price)
        why = ""
        if kind == "hours":
            rate, allowed = Decimal(str(contract.rates.hour)), quantity
            limit = Decimal(str(contract.work_orders[row["ref"]])) if row["ref"] in contract.work_orders else None
            if limit is None:
                why, allowed = "no_order", Decimal()
                text = f"Work order '{row['ref']}' is not approved." if row["ref"] else "No work order on this line."
            else:
                allowed = min(quantity, max(limit - hours[row["ref"]], Decimal()))
                hours[row["ref"]] += quantity
                if allowed < quantity:
                    why, text = "over_order", f"{row['ref']} allows {float(limit):g} hours in all."
        else:
            allowed = Decimal(1)
            rate = Decimal(str(fixed.get(key, 0) if kind == "fixed" else getattr(contract.rates, kind)))
            entry = known[kind].get(key) if kind != "fixed" else (("", None) if key in fixed else None)
            if entry is None:
                why, text = "unknown", f"{item or 'This item'} is not in the {'contract' if kind == 'fixed' else kind + ' list'}."
            elif (kind, key) in seen:
                why, text = "repeat", f"{item} is already on this invoice."
            elif kind == "user" and entry[0] in ("shared", "service"):
                why, text = "shared", f"{item} is a {entry[0]} account, not a person."
            elif entry[1] and entry[1] < review.first:
                gone = f"{entry[1].day} {entry[1]:%B %Y}"
                why, text = ("left", f"Left on {gone}.") if kind == "user" else ("retired", f"Retired on {gone}.")
            elif quantity > 1:
                why, text = "repeat", f"Billed {float(quantity):g} times."
            if why and not (why == "repeat" and (kind, key) not in seen):
                allowed = Decimal()
            seen.add((kind, key))
        due = min(billed, money(allowed * min(price, rate)))
        if not why and due < billed:
            why, text = "rate", f"Billed at ${price:,.2f}; the contract says ${rate:,.2f}."
        invoiced += billed
        if why:
            ident = f"invoice:{row['line']}:{why}"
            yes = ident in accepted
            findings.append({"id": ident, "line": int(row["line"]), "kind": why, "item": item, "billed": float(billed),
                             "amount": float(billed - due), "text": text, "clause": CLAUSE[why],
                             "can_accept": True, "accepted": yes})
            due = billed if yes else due
        owed += due
        if kind != "hours":
            recurring += due

    active = [("person", k) for k, (kind, gone) in people.items()
              if kind == "person" and not (gone and gone < review.first) and ("user", k) not in seen]
    active += [("device", k) for k, (_, gone) in devices.items()
               if not (gone and gone < review.first) and ("device", k) not in seen]
    names = {"person": people, "device": devices}
    result = {
        "invoiced": float(invoiced), "owed": float(owed), "overbilled": float(invoiced - owed),
        "recurring": float(recurring), "lines": len(numbers), "findings": findings,
        "uncovered": [{"kind": kind, "id": k.upper() if kind == "device" else k,
                       "note": names[kind][k][0] if kind == "device" else ""} for kind, k in active]}
    return result, errors


def _list(file: str, text: str, key: str, kind: str, gone: str, errors: list[dict]) -> dict[str, tuple[str, date | None]]:
    out: dict[str, tuple[str, date | None]] = {}
    for line, row in table(file, text, [key, kind, gone], 5000, errors):
        name = row[key].lower()
        if not name or name in out:
            errors.append(error(file, line, f"{row[key]} appears twice" if name else f"no {key}"))
            continue
        if file == "people" and row[kind].lower() not in ("person", "shared", "service"):
            errors.append(error(file, line, f"kind '{row[kind]}' is not person, shared or service"))
            continue
        try:
            day = date.fromisoformat(row[gone]) if row[gone] else None
        except ValueError:
            errors.append(error(file, line, f"'{row[gone]}' is not a date; write 2026-11-03"))
            continue
        out[name] = (row[kind].lower() if file == "people" else row[kind], day)
    return out
