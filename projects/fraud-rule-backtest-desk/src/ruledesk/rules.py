"""A rule is data. It compiles to one parameterised window query, so the screen can show exactly what ran."""

from __future__ import annotations

import sqlite3
from typing import Literal

from pydantic import BaseModel, Field


class Rule(BaseModel):
    name: str = Field(min_length=3, max_length=80)
    kind: Literal["deposit", "transfer_in", "transfer_out", "card"]
    min_amount: float = Field(ge=0, le=1_000_000)
    max_amount: float = Field(ge=0, le=1_000_000)
    window_hours: int = Field(ge=1, le=720)
    min_count: int = Field(ge=1, le=50)
    min_total: float = Field(default=0, ge=0, le=10_000_000)
    new_device_only: bool = False
    cashout_percent: int = Field(default=0, ge=0, le=100)
    cashout_hours: int = Field(default=72, ge=1, le=720)


def compile_sql(rule: Rule) -> tuple[str, dict]:
    device = "AND new_device = 1" if rule.new_device_only else ""
    cashout = (
        """
  AND (SELECT COALESCE(SUM(o.amount), 0) FROM txns o
       WHERE o.kind = 'transfer_out' AND o.account_id = w.account_id
         AND o.at > w.at AND o.at <= w.at + :cashout_seconds) >= w.total * :cashout_share"""
        if rule.cashout_percent
        else ""
    )
    sql = f"""WITH w AS (
  SELECT account_id, at,
         COUNT(*) OVER win AS n,
         SUM(amount) OVER win AS total
  FROM txns
  WHERE kind = :kind AND amount BETWEEN :min_amount AND :max_amount {device}
  WINDOW win AS (PARTITION BY account_id ORDER BY at
                 RANGE BETWEEN {int(rule.window_hours) * 3600} PRECEDING AND CURRENT ROW)
)
SELECT w.account_id, MIN(w.at) AS first_hit, MAX(w.n) AS n, MAX(w.total) AS total
FROM w
WHERE w.n >= :min_count AND w.total >= :min_total{cashout}
GROUP BY w.account_id
ORDER BY first_hit"""
    params = {
        "kind": rule.kind,
        "min_amount": rule.min_amount,
        "max_amount": rule.max_amount,
        "min_count": rule.min_count,
        "min_total": rule.min_total,
    }
    if rule.cashout_percent:
        params["cashout_seconds"] = rule.cashout_hours * 3600
        params["cashout_share"] = rule.cashout_percent / 100
    return sql, params


def backtest(db: sqlite3.Connection, rule: Rule, scheme: str) -> dict:
    sql, params = compile_sql(rule)
    labels = dict(db.execute("SELECT id, scheme FROM accounts"))
    alerts = [
        {"account_id": a, "first_hit": first, "count": n, "total": round(total, 2), "label": labels[a]}
        for a, first, n, total in db.execute(sql, params)
    ]
    targets = {a for a, s in labels.items() if s == scheme}
    hit = {x["account_id"] for x in alerts}
    caught = hit & targets
    fraud = sum(1 for x in alerts if x["label"])
    weeks = db.execute("SELECT MAX(at) FROM txns").fetchone()[0] / (7 * 86400)
    return {
        "alerts": alerts,
        "summary": {
            "alerts": len(alerts),
            "caught": len(caught),
            "targets": len(targets),
            "missed": sorted(targets - hit),
            "false_positives": len(alerts) - fraud,
            "precision": round(fraud / len(alerts), 2) if alerts else 0.0,
            "recall": round(len(caught) / len(targets), 2) if targets else 0.0,
            "per_week": round(len(alerts) / weeks, 1),
        },
        "sql": sql,
        "params": params,
    }


BIG = 1_000_000

SCENARIOS = [
    {
        "id": "structuring",
        "title": "Cash deposits kept under 10,000",
        "story": "Cash is split into deposits just below the 10,000 reporting line, then wired out.",
        "live": Rule(name="Single cash deposit over 10,000", kind="deposit", min_amount=10000, max_amount=BIG,
                     window_hours=24, min_count=1),
        "draft": Rule(name="Repeated near-threshold deposits", kind="deposit", min_amount=8000, max_amount=9999.99,
                      window_hours=72, min_count=3),
    },
    {
        "id": "mule",
        "title": "Mule accounts: many in, one out",
        "story": "Small transfers from many people land on one account and leave within a day.",
        "live": Rule(name="Incoming transfer over 5,000", kind="transfer_in", min_amount=5000, max_amount=BIG,
                     window_hours=24, min_count=1),
        "draft": Rule(name="Fan-in followed by cash-out", kind="transfer_in", min_amount=100, max_amount=2000,
                      window_hours=24, min_count=5, cashout_percent=80, cashout_hours=48),
    },
    {
        "id": "takeover",
        "title": "Account takeover",
        "story": "A device never seen before sends large transfers to a new payee.",
        "live": Rule(name="Any transfer over 2,500", kind="transfer_out", min_amount=2500, max_amount=BIG,
                     window_hours=24, min_count=1),
        "draft": Rule(name="Repeat large transfers from a new device", kind="transfer_out", min_amount=2500,
                      max_amount=BIG, window_hours=2, min_count=2, new_device_only=True),
    },
    {
        "id": "card testing",
        "title": "Card testing",
        "story": "A script tries a stolen card with tiny charges before one big purchase.",
        "live": Rule(name="Card charge over 2,000", kind="card", min_amount=2000, max_amount=BIG, window_hours=1,
                     min_count=1),
        "draft": Rule(name="Burst of tiny charges", kind="card", min_amount=0, max_amount=3, window_hours=1,
                      min_count=6),
    },
]
