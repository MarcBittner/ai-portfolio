"""The audit. Every amount and verdict comes from here, never from a model."""
from __future__ import annotations

from datetime import date, timedelta

from demurrage_audit import data

DAY = timedelta(days=1)
RULES = {
    "FREE_TIME": "billed during free time",
    "HOLD": "billed while the container was on a customs hold",
    "CLOSED": "billed on a day the terminal was closed",
    "NO_APPOINTMENT": "billed when no empty return appointment was available",
    "AFTER_END": "billed after the container had already left or been returned",
    "RATE": "daily rate above the tariff",
    "DUPLICATE": "same container, charge and days already billed on an earlier line",
    "LATE_INVOICE": f"invoice issued more than {data.INVOICE_WINDOW_DAYS} days after the last charge",
    "FEED_CONFLICT": "the two feeds disagree and the difference changes the amount",
    "MISSING_EVENT": "no event shows when the clock started or stopped",
}


def days(a: date, b: date):
    while a <= b:
        yield a
        a += DAY


def excluded_days(events, cntr: str, charge: str, extra=()) -> dict[date, str]:
    out: dict[date, str] = {}
    holds = sorted(d for c, k, d in events if c == cntr and k == "hold_on")
    releases = sorted(d for c, k, d in events if c == cntr and k == "hold_off")
    for start in holds:
        end = next((r for r in releases if r >= start), start)
        out.update({d: "HOLD" for d in days(start, end)})
    for c, k, d in events:
        if k == "closed" and c in ("*", cntr):
            out[d] = "CLOSED"
        if k == "no_appointment" and c in ("*", cntr) and charge == "detention":
            out[d] = "NO_APPOINTMENT"
    if charge == "detention":
        for a, b in extra:
            out.update({d: "NO_APPOINTMENT" for d in days(a, b)})
    return out


def _price(line, start: date, end: date, excluded, tariff) -> tuple[int, list[dict]]:
    counts_all = tariff["free_counts"] == "calendar days"
    free_left, status = tariff["free_days"], {}
    for d in days(start + DAY, end):
        if d in excluded:
            status[d] = excluded[d]
        elif free_left:
            status[d] = "FREE_TIME"
            if counts_all or (d.weekday() < 5 and d not in data.HOLIDAYS):
                free_left -= 1
        else:
            status[d] = "CHARGEABLE"
    _, _, _, a, b, billed_rate = line
    rate = min(billed_rate, tariff["rate"])
    calendar = []
    for d in days(date.fromisoformat(a), date.fromisoformat(b)):
        s = "AFTER_END" if d > end else status.get(d, "FREE_TIME")
        calendar.append({"date": d.isoformat(), "status": s, "billed": billed_rate,
                         "allowed": rate if s == "CHARGEABLE" else 0})
    return sum(c["allowed"] for c in calendar), calendar


def audit_line(line, events, earlier=(), extra=(), issued: date | None = None) -> dict:
    lid, cntr, charge, a, b, billed_rate = line
    issued = issued or data.INVOICE["issued"]
    tariff = data.TARIFF[charge]
    first, last = date.fromisoformat(a), date.fromisoformat(b)
    billed = billed_rate * ((last - first).days + 1)
    out = {"line": lid, "container": cntr, "charge": charge, "from": a, "to": b, "rate": billed_rate,
           "billed": billed, "allowed": billed, "overcharge": 0, "at_stake": 0, "calendar": [], "findings": []}

    def finish(verdict, allowed, findings):
        out.update(verdict=verdict, allowed=allowed, overcharge=billed - allowed if verdict == "dispute" else 0,
                   findings=[{"rule": r, "text": RULES[r], "amount": amt} for r, amt in findings])
        return out

    for prev in earlier:
        if prev[1:3] == (cntr, charge) and date.fromisoformat(prev[3]) <= last and first <= date.fromisoformat(prev[4]):
            return finish("dispute", 0, [("DUPLICATE", billed)])
    if (issued - last).days > data.INVOICE_WINDOW_DAYS:
        return finish("dispute", 0, [("LATE_INVOICE", billed)])
    starts = sorted(d for c, k, d in events if c == cntr and k == tariff["start"])
    ends = sorted(d for c, k, d in events if c == cntr and k == tariff["end"])
    if not starts or not ends:
        out["at_stake"] = billed
        return finish("review", billed, [("MISSING_EVENT", billed)])
    excluded = excluded_days(events, cntr, charge, extra)
    options = [_price(line, s, e, excluded, tariff) for s in starts for e in ends]
    amounts = sorted({o[0] for o in options})
    allowed, calendar = options[-1]
    out["calendar"] = calendar
    if len(amounts) > 1:
        out["at_stake"] = amounts[-1] - amounts[0]
        out["range"] = [amounts[0], amounts[-1]]
        return finish("review", billed, [("FEED_CONFLICT", out["at_stake"])])
    by_rule: dict[str, int] = {}
    for c in calendar:
        if c["status"] != "CHARGEABLE":
            by_rule[c["status"]] = by_rule.get(c["status"], 0) + c["billed"]
        elif c["billed"] > c["allowed"]:
            by_rule["RATE"] = by_rule.get("RATE", 0) + c["billed"] - c["allowed"]
    return finish("dispute" if by_rule else "ok", allowed, list(by_rule.items()))


def audit(events, lines=None, extra=(), issued: date | None = None) -> dict:
    lines = data.LINES if lines is None else lines
    results = [audit_line(ln, events, lines[:i], extra, issued) for i, ln in enumerate(lines)]
    totals = {"billed": sum(r["billed"] for r in results),
              "dispute": sum(r["overcharge"] for r in results),
              "review": sum(r["at_stake"] for r in results),
              "lines_ok": sum(r["verdict"] == "ok" for r in results),
              "lines_dispute": sum(r["verdict"] == "dispute" for r in results),
              "lines_review": sum(r["verdict"] == "review" for r in results)}
    return {"lines": results, "totals": totals}
