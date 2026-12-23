"""Totals, the two ways of updating them, and the checks that decide whether an update is published."""

from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal

import psycopg

from . import data

CENT = Decimal("0.01")

LINES = """
SELECT t.id, t.entity, t.booked, to_char(t.booked, 'YYYY-MM') AS month, t.account, t.memo, t.amount, t.currency,
       r.usd_per_unit AS rate, round(t.amount * r.usd_per_unit, 2) AS usd
FROM txn t JOIN fx_rate r ON r.currency = t.currency AND r.month = to_char(t.booked, 'YYYY-MM')
"""


def rebuild(c) -> None:
    c.execute("DELETE FROM rollup")
    c.execute(f"INSERT INTO rollup SELECT entity, month, account, sum(usd) FROM ({LINES}) x GROUP BY 1, 2, 3")


def line(c, txn_id: str) -> dict | None:
    return c.execute(LINES + " WHERE t.id = %s", (txn_id,)).fetchone()


def _add(c, row: dict, usd: Decimal) -> None:
    c.execute("INSERT INTO rollup VALUES (%s,%s,%s,%s) ON CONFLICT (entity, month, account) "
              "DO UPDATE SET usd = rollup.usd + excluded.usd", (row["entity"], row["month"], row["account"], usd))


def reviewed_update(c, before: dict | None, after: dict | None) -> None:
    if before:
        _add(c, before, -before["usd"])
    if after:
        _add(c, after, after["usd"])


def agent_draft_update(c, before: dict | None, after: dict | None) -> None:
    """The plausible first draft: posts the difference to the row's current line and never handles removals."""
    if after:
        _add(c, after, after["usd"] - (before["usd"] if before else 0))


METHODS = {"agent": agent_draft_update, "reviewed": reviewed_update}


def recalculate(c) -> dict[tuple, Decimal]:
    """Full rebuild in Decimal from raw rows, sharing no SQL with the totals it checks."""
    rates = {(r["currency"], r["month"]): r["usd_per_unit"] for r in c.execute("SELECT * FROM fx_rate")}
    totals: dict[tuple, Decimal] = defaultdict(Decimal)
    for t in c.execute("SELECT * FROM txn"):
        month = t["booked"].strftime("%Y-%m")
        usd = (t["amount"] * rates[(t["currency"], month)]).quantize(CENT, ROUND_HALF_UP)
        totals[(t["entity"], month, t["account"])] += usd
    return totals


def stored(c) -> dict[tuple, Decimal]:
    return {(r["entity"], r["month"], r["account"]): r["usd"] for r in c.execute("SELECT * FROM rollup")}


def month_name(month: str) -> str:
    return {"2026-09": "Sep", "2026-10": "Oct", "2026-11": "Nov"}[month]


def checks(c) -> list[dict]:
    have, want = stored(c), recalculate(c)
    wrong = [
        {"entity": e, "month": m, "account": a, "published": f"{have.get((e, m, a), 0):.2f}",
         "rebuilt": f"{want.get((e, m, a), 0):.2f}"}
        for e, m, a in sorted(set(have) | set(want))
        if have.get((e, m, a), 0) != want.get((e, m, a), 0)
    ]
    ic = []
    for m in data.MONTHS:
        net = sum((v for (_, month, a), v in have.items() if month == m and a == data.INTERCOMPANY_IN), Decimal(0))
        net -= sum((v for (_, month, a), v in have.items() if month == m and a == data.INTERCOMPANY_OUT), Decimal(0))
        if net:
            ic.append(f"{month_name(m)} is out by ${net:,.2f}")
    closed = []
    for r in c.execute("SELECT * FROM signed_off ORDER BY month").fetchall():
        now = sum((v for (_, month, _), v in have.items() if month == r["month"]), Decimal(0))
        if now != r["usd"]:
            closed.append(f"{month_name(r['month'])} moved by ${now - r['usd']:,.2f}")
    return [
        {"name": "Updated totals equal a full rebuild", "passed": not wrong,
         "detail": [f"{data.ENTITIES[w['entity']][0]}, {w['account']}, {month_name(w['month'])}: update says "
                    f"${Decimal(w['published']):,.2f}, rebuild says ${Decimal(w['rebuilt']):,.2f}" for w in wrong]},
        {"name": "Intercompany fees cancel to zero", "passed": not ic, "detail": ic},
        {"name": "Signed-off months did not move", "passed": not closed, "detail": closed},
    ]


class AlreadyApplied(Exception):
    pass


def sync(c, method: str) -> dict:
    """Apply the waiting changes and publish them only if every check passes."""
    changes = c.execute("SELECT * FROM pending_change ORDER BY seq FOR UPDATE").fetchall()
    if not changes:
        raise AlreadyApplied
    update = METHODS[method]
    old = stored(c)
    with c.transaction() as attempt:
        for ch in changes:
            before = line(c, ch["txn_id"])
            if ch["kind"] == "deleted":
                c.execute("DELETE FROM txn WHERE id = %s", (ch["txn_id"],))
            else:
                c.execute(
                    "INSERT INTO txn VALUES (%(txn_id)s,%(entity)s,%(booked)s,%(account)s,%(memo)s,%(amount)s,"
                    "%(currency)s) ON CONFLICT (id) DO UPDATE SET booked = excluded.booked, "
                    "account = excluded.account, amount = excluded.amount", ch)
            update(c, before, line(c, ch["txn_id"]))
        results = checks(c)
        new = stored(c)
        published = all(r["passed"] for r in results)
        if published:
            c.execute("DELETE FROM pending_change")
        else:
            raise psycopg.Rollback(attempt)
    failed = sum(len(r["detail"]) for r in results)
    summary = f"{len(changes)} changes published" if published else f"rejected: {failed} totals wrong, nothing changed"
    c.execute("INSERT INTO sync_run (method, published, summary) VALUES (%s,%s,%s)", (method, published, summary))
    changed = sorted({(k[1], k[2]) for k in set(old) | set(new) if old.get(k, 0) != new.get(k, 0)})
    return {"published": published, "checks": results,
            "changed": [{"month": m, "account": a} for m, a in changed] if published else []}
