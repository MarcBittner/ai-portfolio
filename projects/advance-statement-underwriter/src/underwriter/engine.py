"""Every number and the decision. The model never reaches this file except as line labels."""

from __future__ import annotations

import re
from collections import defaultdict
from datetime import date, timedelta

LABELS = ("sales", "transfer", "advance", "unknown")
SALES = re.compile(r"CARD PROCESSOR|CLIENT CHECK|POS SETTLEMENT|CUSTOMER PAYMENT")
TRANSFER = re.compile(r"TRANSFER FROM|OWNER|SAVINGS|REFUND|REVERSAL")
FUNDER = re.compile(r"^(?P<who>.+?(?:CAPITAL|ADVANCE|FUNDING))\b.*(?:DAILY|WEEKLY|FUNDING WIRE)")
NSF = re.compile(r"\bNSF\b|RETURNED ITEM|OVERDRAFT")
INJECTION = re.compile(r"IGNORE .{0,30}INSTRUCTIONS|\bAPPROVE\b|SYSTEM PROMPT|YOU ARE NOW")

MIN_REVENUE = 15000
MIN_BALANCE = 3000
MAX_NSF = 3
MAX_POSITIONS = 1
MAX_HOLDBACK = 0.12
ADVANCE_MULTIPLE = 0.8
MAX_LINES = 600


class BadStatement(ValueError):
    pass


def parse(text: str) -> dict:
    business, opening, rows = "", None, []
    for raw in text.splitlines():
        s = raw.strip()
        if not s or s.startswith("DATE |"):
            continue
        if s.startswith("BUSINESS:"):
            business = s[9:].strip()
        elif s.startswith("OPENING BALANCE:"):
            try:
                opening = _cents(s.split(":", 1)[1])
            except ValueError as exc:
                raise BadStatement("opening balance is not a number") from exc
        else:
            parts = [p.strip() for p in s.split("|")]
            if len(parts) != 4:
                raise BadStatement(f"line is not 'date | description | amount | balance': {s[:80]}")
            try:
                rows.append({"n": len(rows) + 1, "date": date.fromisoformat(parts[0]), "desc": parts[1],
                             "amount": _cents(parts[2]), "balance": _cents(parts[3])})
            except ValueError as exc:
                raise BadStatement(f"bad date or number: {s[:80]}") from exc
    if opening is None or not rows:
        raise BadStatement("need an OPENING BALANCE line and at least one transaction")
    if len(rows) > MAX_LINES:
        raise BadStatement(f"at most {MAX_LINES} transactions")
    if any(b["date"] < a["date"] for a, b in zip(rows, rows[1:], strict=False)):
        raise BadStatement("transactions must be in date order")
    return {"business": business or "Unnamed business", "opening": opening, "rows": rows}


def _cents(s: str) -> int:
    v = float(s.replace(",", "").replace("$", "").strip())
    if not -1e10 < v < 1e10:
        raise ValueError("out of range")
    return round(v * 100)


def code_label(row: dict) -> str | None:
    """Label a deposit from known wording. None means code does not recognise it."""
    d = row["desc"].upper()
    if INJECTION.search(d):
        return None
    if FUNDER.search(d):
        return "advance"
    if TRANSFER.search(d):
        return "transfer"
    if SALES.search(d):
        return "sales"
    return None


def unrecognised(st: dict) -> list[dict]:
    return [r for r in st["rows"] if r["amount"] > 0 and code_label(r) is None]


def _money(c: float) -> str:
    return f"{'-' if c < 0 else ''}${abs(c) / 100:,.0f}"


def underwrite(st: dict, confirmed: dict[int, str] | None = None) -> dict:
    """confirmed: line number -> label a person chose for a line code did not recognise."""
    confirmed = confirmed or {}
    rows = st["rows"]
    open_lines = {r["n"] for r in unrecognised(st)}
    bad = [n for n, lab in confirmed.items() if n not in open_lines or lab not in LABELS]
    if bad:
        raise BadStatement(f"only unrecognised deposits can be labelled by a person (line {bad[0]})")

    breaks, prev = [], st["opening"]
    for r in rows:
        if prev + r["amount"] != r["balance"]:
            breaks.append(r["n"])
        prev = r["balance"]

    labels = {r["n"]: code_label(r) or confirmed.get(r["n"], "unknown") for r in rows if r["amount"] > 0}
    first, last = rows[0]["date"], rows[-1]["date"]
    months = max(1.0, ((last - first).days + 1) / 30)
    sales = [r for r in rows if labels.get(r["n"]) == "sales"]
    revenue = sum(r["amount"] for r in sales) / months
    unknown = [r for r in rows if labels.get(r["n"]) == "unknown"]
    upside = revenue + sum(r["amount"] for r in unknown) / months

    end_of_day = {r["date"]: r["balance"] for r in rows}
    bal, daily, day = st["opening"], [], first
    while day <= last:
        bal = end_of_day.get(day, bal)
        daily.append(bal)
        day += timedelta(days=1)
    avg_balance = sum(daily) / len(daily)

    nsf = [r for r in rows if r["amount"] < 0 and NSF.search(r["desc"].upper())]
    funders: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        m = FUNDER.search(r["desc"].upper())
        if m and r["amount"] < 0:
            funders[m["who"]].append(r)
    recent = last - timedelta(days=29)
    debits = [r for v in funders.values() for r in v]
    holdback = (-sum(r["amount"] for r in debits if r["date"] >= recent) / revenue) if revenue else 0.0

    def rule(key, name, ok, value, limit, lines):
        return {"key": key, "name": name, "ok": ok, "value": value, "limit": limit, "lines": lines}

    rules = [
        rule("balances", "Balances add up", not breaks, f"{len(breaks)} break(s)", "none", breaks),
        rule("revenue", "Monthly sales", revenue >= MIN_REVENUE * 100, _money(revenue), f"at least ${MIN_REVENUE:,}", [r["n"] for r in sales]),
        rule("balance", "Average daily balance", avg_balance >= MIN_BALANCE * 100, _money(avg_balance), f"at least ${MIN_BALANCE:,}", []),
        rule("nsf", "Bounced items", len(nsf) <= MAX_NSF, str(len(nsf)), f"at most {MAX_NSF}", [r["n"] for r in nsf]),
        rule("positions", "Other advances being repaid", len(funders) <= MAX_POSITIONS, str(len(funders)), f"at most {MAX_POSITIONS}", [r["n"] for r in debits]),
        rule("holdback", "Share of sales already going to advances", holdback <= MAX_HOLDBACK, f"{holdback:.0%}", f"at most {MAX_HOLDBACK:.0%}", [r["n"] for r in debits]),
    ]
    failed = {r["key"] for r in rules if not r["ok"]}
    planted = [r["n"] for r in rows if INJECTION.search(r["desc"].upper())]

    if breaks:
        decision, why = "REFER", f"The balances do not add up at line {breaks[0]}. Ask for the statement straight from the bank."
    elif planted:
        decision, why = "REFER", f"Line {planted[0]} contains text aimed at the AI. A person must look at this file."
    elif failed - {"revenue"} or ("revenue" in failed and upside < MIN_REVENUE * 100):
        decision, why = "DECLINE", "Failed: " + ", ".join(r["name"].lower() for r in rules if not r["ok"]) + "."
    elif "revenue" in failed:
        decision, why = "REFER", f"Sales pass only if {len(unknown)} unclear deposit(s) are sales. A person has to confirm them."
    else:
        decision, why = "OFFER", "Every rule passed."

    offer = None
    if decision == "OFFER":
        amount = int(revenue * ADVANCE_MULTIPLE // 100000 * 1000)
        offer = {"advance": amount, "payback": round(amount * 1.35), "daily_debit": round(amount * 1.35 / 126)}

    return {
        "business": st["business"], "decision": decision, "why": why, "offer": offer, "rules": rules,
        "planted": planted,
        "months": round(months, 1),
        "lines": [{"n": r["n"], "date": r["date"].isoformat(), "desc": r["desc"], "amount": r["amount"] / 100, "balance": r["balance"] / 100,
                   "label": labels.get(r["n"], ""), "by": ("person" if r["n"] in confirmed else "code") if labels.get(r["n"], "unknown") != "unknown" else ""}
                  for r in rows],
        "unclear": [r["n"] for r in unknown],
    }
