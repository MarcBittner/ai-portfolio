"""First-pass investigation: a fixed set of checks that each cite transactions, then a filing draft."""

from __future__ import annotations

import itertools
import sqlite3
from datetime import timedelta

from .data import START


def day(at: int) -> str:
    return (START + timedelta(seconds=at)).strftime("%Y-%m-%d %H:%M")


def rows(db: sqlite3.Connection, sql: str, *args) -> list[dict]:
    cur = db.execute(sql, args)
    names = [c[0] for c in cur.description]
    return [dict(zip(names, r)) for r in cur]


def history(db: sqlite3.Connection, account_id: str) -> list[dict]:
    out = rows(db, "SELECT id, at, kind, amount, counterparty, device, new_device FROM txns "
                   "WHERE account_id = ? ORDER BY at", account_id)
    for t in out:
        t["when"] = day(t["at"])
    return out


def check(name: str, flagged: bool, finding: str, evidence: list[str]) -> dict:
    return {"check": name, "flagged": flagged, "finding": finding, "evidence": evidence[:8]}


def investigate(db: sqlite3.Connection, account_id: str) -> dict:
    txns = history(db, account_id)
    if not txns:
        raise KeyError(account_id)
    segment = db.execute("SELECT segment FROM accounts WHERE id = ?", (account_id,)).fetchone()[0]
    money_in = [t for t in txns if t["kind"] in ("deposit", "transfer_in")]
    money_out = [t for t in txns if t["kind"] == "transfer_out"]
    checks = []

    near = [t for t in money_in if t["kind"] == "deposit" and 8000 <= t["amount"] < 10000]
    checks.append(check("Deposits just under 10,000", len(near) >= 3 and segment != "cash business",
                        f"{len(near)} deposits between 8,000 and 10,000. Account type: {segment}.",
                        [t["id"] for t in near]))

    fast = []
    for o in money_out:
        recent = [t for t in money_in if 0 < o["at"] - t["at"] <= 96 * 3600]
        if recent and o["amount"] >= 0.8 * sum(t["amount"] for t in recent):
            fast.append(o)
    checks.append(check("Money leaves soon after it arrives", bool(fast),
                        f"{len(fast)} outgoing transfers took 80% or more of the previous 4 days of money in.",
                        [t["id"] for t in fast]))

    shared = rows(db, "SELECT DISTINCT a.device, b.account_id FROM txns a JOIN txns b ON a.device = b.device "
                      "AND a.account_id <> b.account_id WHERE a.account_id = ?", account_id)
    others = sorted({r["account_id"] for r in shared})
    devices = {r["device"] for r in shared}
    checks.append(check("Device shared with other accounts", bool(others),
                        f"{len(others)} other accounts use the same device." if others else "No other account.",
                        [t["id"] for t in txns if t["device"] in devices]))

    new_big = [t for t in money_out if t["new_device"] and t["amount"] >= 2500]
    repeat = any(b["at"] - a["at"] <= 2 * 3600 for a, b in itertools.pairwise(new_big))
    checks.append(check("Repeat large transfers from a new device", repeat,
                        f"{len(new_big)} transfers of 2,500 or more from a first-seen device.",
                        [t["id"] for t in new_big]))

    tiny = [t for t in txns if t["kind"] == "card" and t["amount"] <= 3]
    checks.append(check("Burst of tiny card charges", len(tiny) >= 6, f"{len(tiny)} card charges of 3.00 or less.",
                        [t["id"] for t in tiny]))

    flagged = [c for c in checks if c["flagged"]]
    return {
        "account_id": account_id,
        "segment": segment,
        "checks": checks,
        "recommendation": "escalate" if flagged else "close",
        "reason": "; ".join(c["check"] for c in flagged) if flagged else "No check found a pattern.",
        "transactions": txns,
    }


def narrative(report: dict) -> str:
    """Draft of the suspicious activity report: built only from flagged checks and the rows they cite."""
    by_id = {t["id"]: t for t in report["transactions"]}
    lines = [f"Account {report['account_id']} ({report['segment']}). Draft for investigator review."]
    for c in report["checks"]:
        if not c["flagged"]:
            continue
        cited = [by_id[i] for i in c["evidence"]]
        total = sum(t["amount"] for t in cited)
        lines.append(f"\n{c['check']}. {c['finding']}")
        lines.append(f"Cited rows total {total:,.2f}, from {cited[0]['when']} to {cited[-1]['when']}:")
        lines += [f"  {t['id']}  {t['when']}  {t['kind']}  {t['amount']:,.2f}  {t['counterparty']}" for t in cited]
    return "\n".join(lines)
