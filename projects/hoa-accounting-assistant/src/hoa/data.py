"""Synthetic association data and its bronze -> silver -> gold pipeline."""
from __future__ import annotations

from datetime import date

AS_OF = date(2026, 12, 20)
UNITS = ["101", "102", "103", "104", "105", "106"]
OWNERS = dict(zip(UNITS, ["R. Alvarez", "J. Chen", "M. Okafor", "S. Patel", "L. Romero",
                          "T. Nguyen"]))
# source -> (days since last load, freshness limit in days)
SOURCES = {"billing": (0, 1), "lockbox": (0, 1), "bank_feed": (3, 1)}


def _bronze() -> list[dict]:
    rows = []
    n = 0

    def add(source, ref, unit, kind, amount, on):
        nonlocal n
        n += 1
        rows.append({"row": f"b{n:03d}", "source": source, "ref": ref, "unit": unit,
                     "kind": kind, "amount": amount, "date": on})

    for u in UNITS:
        for m in ("10", "11", "12"):
            add("billing", f"A-{u}-{m}", u, "charge", "285.00", f"2026-{m}-01")
    for u in ("101", "102", "105", "106"):
        for m in ("10", "11", "12"):
            add("lockbox", f"P-{u}-{m}", u, "payment", "285.00", f"2026-{m}-08")
    add("lockbox", "P-103-10", "103", "payment", "285.00", "2026-10-09")
    add("lockbox", "P-104-10", "104", "payment", "285.00", "2026-10-05")
    add("lockbox", "P-104-11", "104", "payment", "285.00", "2026-11-06")
    add("bank_feed", "D-7741", "104", "deposit", "285.00", "2026-12-16")
    add("lockbox", "P-101-12", "101", "payment", "285.00", "2026-12-08")
    add("billing", "A-119-12", "119", "charge", "285.00", "2026-12-01")
    add("lockbox", "P-102-X", "102", "payment", "28S.00", "2026-12-09")
    add("billing", "V-105-1", "105", "charge", "50.00", "2026-13-01")
    return rows


BRONZE = _bronze()


def silver(bronze: list[dict]) -> tuple[list[dict], list[dict]]:
    clean, rejected, seen = [], [], set()
    for r in bronze:
        reason = None
        if (r["source"], r["ref"]) in seen:
            reason = "duplicate source reference"
        elif r["unit"] not in OWNERS:
            reason = "unit not in the owner register"
        else:
            try:
                cents = round(float(r["amount"]) * 100)
                date.fromisoformat(r["date"])
            except ValueError:
                reason = "amount or date does not parse"
        if reason:
            rejected.append({**r, "reason": reason})
            continue
        seen.add((r["source"], r["ref"]))
        clean.append({**r, "cents": cents})
    return clean, rejected


def money(cents: int) -> str:
    return f"${cents / 100:,.2f}"


def gold(clean: list[dict], extra: list[dict] = ()) -> dict[str, dict]:
    """One account per unit. The ledger is the source of truth; bank deposits are not posted."""
    out = {}
    for u in UNITS:
        rows = [r for r in [*clean, *extra] if r["unit"] == u]
        charged = sum(r["cents"] for r in rows if r["kind"] == "charge")
        paid = sum(r["cents"] for r in rows if r["kind"] == "payment")
        unposted = [r for r in rows if r["kind"] == "deposit"]
        out[u] = {
            "unit": u, "owner": OWNERS[u], "charged": charged, "paid": paid,
            "balance": charged - paid, "unposted": sum(r["cents"] for r in unposted),
            "unposted_refs": [r["ref"] for r in unposted],
            "lineage": [r["row"] for r in rows],
        }
    return out


def freshness() -> list[dict]:
    return [{"source": s, "age_days": age, "limit_days": lim, "stale": age > lim}
            for s, (age, lim) in SOURCES.items()]
