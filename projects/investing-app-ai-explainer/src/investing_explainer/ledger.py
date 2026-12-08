"""Code-owned figures. Everything the explainer may say about money comes from here."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

from .db import NOW

STALE_AFTER = timedelta(hours=24)

_MONTH_SQL = """
SELECT kind, category, COUNT(*) AS n, SUM(amount_cents) AS total, SUM(roundup_cents) AS roundups
FROM transactions {hint}
WHERE user_id = ? AND posted_on >= ? AND posted_on < ?
GROUP BY kind, category
"""


def month_bounds(month: str) -> tuple[str, str]:
    y, m = (int(p) for p in month.split("-"))
    nxt = (y + (m == 12), m % 12 + 1)
    return f"{y:04d}-{m:02d}-01", f"{nxt[0]:04d}-{nxt[1]:02d}-01"


def months(conn: sqlite3.Connection, user_id: int) -> list[str]:
    rows = conn.execute(
        "SELECT DISTINCT substr(posted_on,1,7) m FROM transactions WHERE user_id=? ORDER BY m",
        (user_id,),
    ).fetchall()
    return [r["m"] for r in rows]


def connections(conn: sqlite3.Connection, user_id: int) -> list[dict]:
    out = []
    for r in conn.execute("SELECT * FROM bank_items WHERE user_id=? ORDER BY id", (user_id,)):
        age = NOW - datetime.fromisoformat(r["last_refreshed_at"])
        stale = age > STALE_AFTER
        out.append({
            "id": r["id"],
            "institution": r["institution"],
            "provider_status": r["provider_status"],
            "last_refreshed_at": r["last_refreshed_at"],
            "hours_since_refresh": int(age.total_seconds() // 3600),
            "stale": stale,
            "diagnosis": (
                "Provider reports the link as healthy but no refresh has landed for "
                f"{age.days} days: re-link or check webhook delivery."
                if stale and r["provider_status"] == "good" else ""
            ),
        })
    return out


def month_figures(conn: sqlite3.Connection, user_id: int, month: str) -> dict:
    lo, hi = month_bounds(month)
    rows = conn.execute(_MONTH_SQL.format(hint=""), (user_id, lo, hi)).fetchall()
    by = {(r["kind"], r["category"]): r for r in rows}

    def total(kind: str) -> int:
        return sum(r["total"] for (k, _), r in by.items() if k == kind)

    def count(kind: str) -> int:
        return sum(r["n"] for (k, _), r in by.items() if k == kind)

    spend = {c: -r["total"] for (k, c), r in by.items() if k == "card_spend"}
    top = max(spend.items(), key=lambda kv: kv[1]) if spend else ("none", 0)
    stale = [c["institution"] for c in connections(conn, user_id) if c["stale"]]
    f = {
        "month": month,
        "deposited_cents": total("transfer_in"),
        "invested_cents": -total("buy"),
        "buy_count": count("buy"),
        "dividends_cents": total("dividend"),
        "fees_cents": -total("fee"),
        "card_spend_cents": -total("card_spend"),
        "roundups_cents": sum(r["roundups"] for (k, _), r in by.items() if k == "card_spend"),
        "top_category": top[0],
        "top_category_cents": top[1],
        "stale_connections": len(stale),
        "stale_institutions": stale,
    }
    return f


def explain_plans(conn: sqlite3.Connection) -> dict:
    args = (1, "2026-11-01", "2026-12-01")
    out = {}
    for name, hint in (("without_index", "NOT INDEXED"), ("with_index", "")):
        sql = "EXPLAIN QUERY PLAN " + _MONTH_SQL.format(hint=hint)
        out[name] = [r["detail"] for r in conn.execute(sql, args)]
    return out


def dollars(cents: int) -> str:
    return f"${cents / 100:,.2f}"
