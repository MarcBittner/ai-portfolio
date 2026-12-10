from __future__ import annotations

import sqlite3
import time

from .extract import SIGNALS

RAW_ALL = "SELECT m.company_id, m.tech, COUNT(*) FROM mentions m WHERE ? = 'all' GROUP BY m.company_id, m.tech"
RAW_SIGNAL = (
    "SELECT m.company_id, m.tech, COUNT(*) FROM post_signals s JOIN mentions m ON m.post_id = s.post_id "
    "WHERE s.signal = ? GROUP BY m.company_id, m.tech"
)
ROLLUP = "SELECT company_id, tech, posts FROM rollup WHERE signal = ?"
KINDS = ["all", *SIGNALS]


def overview(db: sqlite3.Connection, signal: str, tech: str = "") -> dict:
    rows = db.execute(ROLLUP, (signal,)).fetchall()
    by_tech: dict[str, list[int]] = {}
    by_company: dict[int, dict[str, int]] = {}
    for company, t, n in rows:
        totals = by_tech.setdefault(t, [0, 0])
        totals[0] += 1
        totals[1] += n
        by_company.setdefault(company, {})[t] = n
    names = dict(db.execute("SELECT id, name FROM companies"))
    accounts = [
        {"id": c, "name": names[c], "score": stack.get(tech, 0) if tech else sum(stack.values()),
         "stack": [{"tech": t, "posts": n} for t, n in sorted(stack.items(), key=lambda kv: (-kv[1], kv[0]))[:7]]}
        for c, stack in by_company.items()
        if not tech or tech in stack
    ]
    accounts.sort(key=lambda a: (-a["score"], a["name"]))
    return {
        "technologies": sorted(
            ({"tech": t, "companies": c, "mentions": n} for t, (c, n) in by_tech.items()), key=lambda r: (-r["companies"], -r["mentions"])
        ),
        "accounts": accounts[:12],
        "matching_accounts": len(accounts),
    }


def evidence(db: sqlite3.Connection, signal: str, company: int, tech: str, limit: int = 6) -> dict:
    where = "m.company_id = ? AND m.tech = ?"
    args: list = [company, tech]
    if signal != "all":
        where += " AND EXISTS (SELECT 1 FROM post_signals s WHERE s.signal = ? AND s.post_id = m.post_id)"
        args.append(signal)
    total = db.execute(f"SELECT COUNT(*) FROM mentions m WHERE {where}", args).fetchone()[0]
    rows = db.execute(
        f"SELECT p.id, p.month, p.title, p.body, m.start, m.stop, m.as_written FROM mentions m JOIN posts p ON p.id = m.post_id "
        f"WHERE {where} ORDER BY p.month DESC, p.id DESC LIMIT ?",
        [*args, limit],
    ).fetchall()
    keys = ("post", "month", "title", "body", "start", "stop", "as_written")
    return {"total": total, "posts": [dict(zip(keys, r, strict=True)) for r in rows]}


def _timed(db: sqlite3.Connection, sql: str, signal: str) -> tuple[list, float, list[str]]:
    best, rows = float("inf"), []
    for _ in range(3):
        t0 = time.perf_counter()
        rows = db.execute(sql, (signal,)).fetchall()
        best = min(best, (time.perf_counter() - t0) * 1000)
    plan = [r[3] for r in db.execute("EXPLAIN QUERY PLAN " + sql, (signal,))]
    return sorted(rows), best, plan


def compare(db: sqlite3.Connection, signal: str) -> dict:
    raw, raw_ms, raw_plan = _timed(db, RAW_ALL if signal == "all" else RAW_SIGNAL, signal)
    fast, fast_ms, fast_plan = _timed(db, ROLLUP, signal)
    return {
        "raw": {"ms": round(raw_ms, 2), "plan": raw_plan},
        "rollup": {"ms": round(fast_ms, 2), "plan": fast_plan},
        "rows": len(fast),
        "identical": raw == fast,
        "speedup": round(raw_ms / max(fast_ms, 0.001), 1),
        "posts": db.execute("SELECT COUNT(*) FROM posts").fetchone()[0],
    }
