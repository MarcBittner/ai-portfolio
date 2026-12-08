"""Deterministic analysis core. No model touches these numbers."""

import math

from .artifacts import Artifact
from .ingest import Room

START, END = "2024-12", "2025-12"


def by_customer(room: Room, month: str) -> dict[str, float]:
    out: dict[str, float] = {}
    for r in room.billing:
        if r["month"] == month:
            out[r["key"]] = out.get(r["key"], 0.0) + r["mrr"]
    return out


def srcs(room: Room, month: str) -> list:
    return [{"file": "billing_export.csv", "line": r["line"]} for r in room.billing if r["month"] == month]


def arr(room: Room) -> Artifact:
    mrr = by_customer(room, END)
    a = Artifact("arr_2025", "ARR at 2025-12", math.fsum(mrr.values()) * 12, "usd",
                 "sum(MRR billed in 2025-12) x 12", srcs(room, END))
    rep = room.reports["billing_export.csv"]
    if rep.duplicates:
        a.notes.append(f"{rep.duplicates} exact duplicate row(s) collapsed before summing")
    if rep.quarantined:
        a.notes.append(f"{len([q for q in rep.quarantined if 'month' in q.reason])} row(s) with an unreadable month were set aside")
    return a


def arr_growth(room: Room) -> Artifact:
    s = math.fsum(by_customer(room, START).values())
    e = math.fsum(by_customer(room, END).values())
    return Artifact("arr_growth", "ARR growth 2024-12 to 2025-12", e / s - 1, "pct",
                    "MRR(2025-12) / MRR(2024-12) - 1", srcs(room, START) + srcs(room, END))


def nrr(room: Room) -> Artifact:
    s, e = by_customer(room, START), by_customer(room, END)
    cohort = {k for k, v in s.items() if v > 0}
    if not room.cfg.nrr_cohort:
        cohort = {k for k in cohort if e.get(k, 0) > 0}
    start = math.fsum(s[k] for k in cohort)
    end = math.fsum(e.get(k, 0) for k in cohort)
    a = Artifact("nrr_2025", "Net revenue retention 2025", end / start, "pct",
                 "MRR(2025-12) of customers active 2024-12 / MRR(2024-12), churned customers included",
                 srcs(room, START) + srcs(room, END))
    lost = [k for k in s if s[k] > 0 and e.get(k, 0) == 0]
    if lost:
        a.notes.append("churned customers kept in the base: " + ", ".join(sorted(lost)))
    return a


def grr(room: Room) -> Artifact:
    s, e = by_customer(room, START), by_customer(room, END)
    kept = math.fsum(min(v, e.get(k, 0)) for k, v in s.items())
    return Artifact("grr_2025", "Gross revenue retention 2025", kept / math.fsum(s.values()), "pct",
                    "sum(min(MRR 2025-12, MRR 2024-12)) / sum(MRR 2024-12)", srcs(room, START) + srcs(room, END))


def logo_retention(room: Room) -> Artifact:
    s, e = by_customer(room, START), by_customer(room, END)
    base = [k for k, v in s.items() if v > 0]
    kept = [k for k in base if e.get(k, 0) > 0]
    return Artifact("logo_retention", "Logo retention 2025", len(kept) / len(base), "pct",
                    "customers billing in both 2024-12 and 2025-12 / customers billing in 2024-12",
                    srcs(room, START))


def top_share(room: Room) -> Artifact:
    e = by_customer(room, END)
    k = max(e, key=e.get)
    a = Artifact("top_customer_share", "Largest customer share of ARR", e[k] / math.fsum(e.values()), "pct",
                 "max customer MRR(2025-12) / total MRR(2025-12)", srcs(room, END))
    a.notes.append(f"largest customer: {k.title()}")
    return a


def gross_margin(room: Room) -> Artifact | None:
    rows = {(r["line"].lower(), r["quarter"]): r for r in room.pnl}
    qs = sorted({r["quarter"] for r in room.pnl})
    if not qs or ("revenue", qs[0]) not in rows or ("cogs", qs[0]) not in rows:
        return None
    rev = math.fsum(rows[("revenue", q)]["amount"] for q in qs)
    cogs = math.fsum(rows[("cogs", q)]["amount"] for q in qs)
    a = Artifact("gross_margin_2025", "Gross margin 2025", (rev + cogs) / rev, "pct",
                 "(revenue + COGS) / revenue over Q1-Q4 2025; COGS is stored negative",
                 [{"file": "pnl_2025.csv", "line": r["src"]} for r in room.pnl if r["line"].lower() in ("revenue", "cogs")])
    if cogs > 0:
        a.notes.append("COGS came out positive: a parenthesised cost was read as income")
    return a


def ar_over_90(room: Room) -> Artifact | None:
    if not room.ar:
        return None
    total = math.fsum(r["amount"] for r in room.ar)
    over = math.fsum(r["amount"] for r in room.ar if r["days"] > 90)
    a = Artifact("ar_over_90_share", "Receivables more than 90 days past due", over / total, "pct",
                 "sum(open amount where days past due > 90) / sum(open amount)",
                 [{"file": "ar_aging.tsv", "line": r["line"]} for r in room.ar])
    unread = getattr(room, "ar_unreadable", [])
    if unread:
        a.notes.append(f"{len(unread)} invoice(s) had an unreadable amount and are not in this total")
    return a


def revenue_check(room: Room) -> dict:
    rows = {(r["line"].lower(), r["quarter"]): r["amount"] for r in room.pnl}
    out = []
    for qi, q in enumerate(("Q1-25", "Q2-25", "Q3-25", "Q4-25"), 1):
        months = [f"2025-{m:02d}" for m in range(3 * qi - 2, 3 * qi + 1)]
        billed = math.fsum(r["mrr"] for r in room.billing if r["month"] in months)
        pnl = rows.get(("revenue", q))
        out.append({"quarter": q, "billing": billed, "pnl": pnl,
                    "gap_pct": None if not pnl else (billed - pnl) / pnl})
    return {"quarters": out, "max_gap_pct": max(abs(o["gap_pct"] or 0) for o in out)}


METRICS = {
    "arr_2025": arr, "arr_growth": arr_growth, "nrr_2025": nrr, "grr_2025": grr,
    "logo_retention": logo_retention, "top_customer_share": top_share,
    "gross_margin_2025": gross_margin, "ar_over_90_share": ar_over_90,
}


def compute_all(room: Room) -> dict[str, Artifact]:
    out = {}
    for k, fn in METRICS.items():
        a = fn(room)
        if a is not None:
            out[k] = a
    return out
