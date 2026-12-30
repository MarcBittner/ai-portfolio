import csv
import hashlib
import io
import json
import re
import sqlite3
from datetime import date
from decimal import Decimal, InvalidOperation

from .contract import COLUMNS, STATUSES, Contract

MAX_ROWS = 2000


class FileRejected(ValueError):
    pass


def parse(text: str) -> list[list[str]]:
    try:
        rows = [r for r in csv.reader(io.StringIO(text.lstrip("\ufeff")), strict=True) if any(c.strip() for c in r)]
    except csv.Error as e:
        raise FileRejected(f"The file is not readable CSV: {e}") from e
    if not rows:
        raise FileRejected("The file is empty.")
    header = [c.strip().lower() for c in rows[0]]
    if header != COLUMNS:
        missing = [c for c in COLUMNS if c not in header]
        extra = [c for c in header if c not in COLUMNS]
        raise FileRejected(
            "The columns do not match the contract, so no row is loaded."
            f" Missing: {', '.join(missing) or 'none'}. Unexpected: {', '.join(extra) or 'none'}."
            f" Expected order: {', '.join(COLUMNS)}."
        )
    body = rows[1:]
    if len(body) > MAX_ROWS:
        raise FileRejected(f"This desk reads at most {MAX_ROWS} rows.")
    return body


def cents(raw: str) -> int | None:
    if not re.fullmatch(r"-?\d{1,12}(\.\d{1,2})?", raw.strip()):
        return None
    try:
        return int(Decimal(raw.strip()) * 100)
    except InvalidOperation:
        return None


def reasons(rec: dict, c: Contract) -> list[str]:
    out = []
    if c.require_ids and not all(rec[k] for k in ("claim_id", "member_id", "provider_id")):
        out.append("missing id")
    amount = cents(rec["amount"])
    if amount is None:
        out.append("amount is not a number")
    elif not 0 <= amount <= round(c.max_amount * 100):
        out.append("amount out of range")
    if c.known_status and rec["status"].lower() not in STATUSES:
        out.append("unknown status")
    if c.date_window:
        try:
            age = (date.fromisoformat(c.file_date) - date.fromisoformat(rec["service_date"])).days
        except ValueError:
            out.append("bad date")
        else:
            if age < 0:
                out.append("service date after the file date")
            elif age > c.max_age_days:
                out.append("service date too old")
    return out


GOLD_SQL = """SELECT provider_id, COUNT(*) AS claims,
       SUM(CASE WHEN status = 'paid' THEN amount_cents ELSE 0 END) AS paid_cents,
       SUM(amount_cents) AS billed_cents
FROM silver GROUP BY provider_id ORDER BY billed_cents DESC, provider_id"""


def money(c: int) -> float:
    return c / 100


def run(text: str, c: Contract) -> dict:
    body = parse(text)
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE silver (claim_id TEXT, member_id TEXT, provider_id TEXT,"
               " service_date TEXT, amount_cents INTEGER, status TEXT)")
    quarantine, seen = [], set()
    received = 0
    for line, row in enumerate(body, start=2):
        rec = dict(zip(COLUMNS, [v.strip() for v in row], strict=False)) if len(row) == len(COLUMNS) else None
        if rec is None:
            quarantine.append({"line": line, "claim_id": row[0].strip() if row else "", "reasons": ["wrong number of fields"]})
            continue
        amount = cents(rec["amount"])
        received += amount or 0
        why = reasons(rec, c)
        if not why and c.unique_claim and rec["claim_id"] in seen:
            why = ["duplicate claim id"]
        if why:
            quarantine.append({"line": line, "claim_id": rec["claim_id"], "reasons": why})
            continue
        seen.add(rec["claim_id"])
        db.execute(
            "INSERT INTO silver VALUES (?,?,?,?,?,?)",
            (rec["claim_id"], rec["member_id"], rec["provider_id"], rec["service_date"], amount, rec["status"].lower()),
        )
    silver_rows, silver_cents = db.execute("SELECT COUNT(*), COALESCE(SUM(amount_cents), 0) FROM silver").fetchone()
    gold = [
        {"provider_id": p, "claims": n, "paid": money(paid), "billed": money(billed)}
        for p, n, paid, billed in db.execute(GOLD_SQL)
    ]
    gold_cents = sum(round(g["billed"] * 100) for g in gold)
    db.close()
    counts: dict[str, int] = {}
    for q in quarantine:
        for r in q["reasons"]:
            counts[r] = counts.get(r, 0) + 1
    result = {
        "bronze": {"rows": len(body), "total": money(received)},
        "silver": {"rows": silver_rows, "total": money(silver_cents)},
        "quarantine": quarantine,
        "reason_counts": dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))),
        "gold": gold,
        "gold_sql": GOLD_SQL,
    }
    result["checks"] = gate(result, c, received, silver_cents, gold_cents)
    result["passed"] = all(x["ok"] for x in result["checks"])
    result["digest"] = hashlib.sha256(json.dumps([body, c.model_dump()], sort_keys=True).encode()).hexdigest()[:16]
    return result


def gate(r: dict, c: Contract, received: int, silver_cents: int, gold_cents: int) -> list[dict]:
    rows, held = r["bronze"]["rows"], len(r["quarantine"])
    pct = 100 * held / rows if rows else 0.0
    checks = [
        {"name": "The file has rows", "ok": rows > 0, "detail": f"{rows} rows received"},
        {
            "name": "Every row is accounted for",
            "ok": r["silver"]["rows"] + held == rows,
            "detail": f"{r['silver']['rows']} accepted + {held} quarantined = {rows} received",
        },
        {
            "name": "Gold totals match the accepted rows",
            "ok": gold_cents == silver_cents,
            "detail": f"gold {gold_cents / 100:,.2f}, silver {silver_cents / 100:,.2f}",
        },
        {
            "name": "Quarantine stays under the agreed limit",
            "ok": pct <= c.max_quarantine_pct,
            "detail": f"{pct:.1f}% quarantined, limit {c.max_quarantine_pct:g}%",
        },
    ]
    if c.expected_rows is None or c.expected_total is None:
        missing = "enter the sender's row count and amount total"
        checks.append({"name": "Matches the sender's control totals", "ok": False, "detail": missing})
    else:
        ok = rows == c.expected_rows and received == round(c.expected_total * 100)
        checks.append(
            {
                "name": "Matches the sender's control totals",
                "ok": ok,
                "detail": f"sender: {c.expected_rows} rows, {c.expected_total:,.2f}; received: {rows} rows, {received / 100:,.2f}",
            }
        )
    return checks
