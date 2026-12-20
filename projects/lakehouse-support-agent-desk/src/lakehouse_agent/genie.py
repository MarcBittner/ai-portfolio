"""Plain-language questions answered by one read-only SQL statement from a reviewed list. Anything else is refused, not guessed."""

import re
import sqlite3

QUESTIONS = [
    {"id": "overdue_plan", "ask": "Which plan has the most overdue invoices?", "words": {"overdue", "plan", "invoices", "unpaid", "late"},
     "sql": "SELECT * FROM gold.overdue_by_plan"},
    {"id": "tickets_week", "ask": "How many tickets came in each week?", "words": {"tickets", "week", "volume", "weekly"},
     "sql": "SELECT * FROM gold.weekly_ticket_volume"},
    {"id": "risky_accounts", "ask": "Which accounts owe the most and are also opening tickets?", "words": {"accounts", "owe", "tickets", "risk", "risky", "most"},
     "sql": "SELECT account_id, plan, overdue_amount, tickets FROM gold.account_health WHERE tickets > 0 ORDER BY overdue_amount DESC LIMIT 5"},
]
FORBIDDEN = re.compile(r"\b(insert|update|delete|drop|alter|attach|create|pragma)\b", re.I)


def match(text: str) -> dict | None:
    words = set(re.findall(r"[a-z]+", text.lower()))
    best = max(QUESTIONS, key=lambda q: len(q["words"] & words))
    return best if len(best["words"] & words) >= 2 else None


def ask(db: sqlite3.Connection, text: str) -> dict:
    q = match(text)
    if not q:
        return {"answered": False, "reason": "No reviewed query covers that question. Ask about overdue invoices, weekly ticket volume or risky accounts."}
    assert not FORBIDDEN.search(q["sql"])
    cur = db.execute(q["sql"])
    cols = [c[0] for c in cur.description]
    return {"answered": True, "question": q["ask"], "sql": q["sql"], "columns": cols, "rows": [list(r) for r in cur.fetchall()]}
