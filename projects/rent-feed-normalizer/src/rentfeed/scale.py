import random
import time

from . import db

SQL = (
    "SELECT property, unit, rent_cents FROM units WHERE status = 'vacant' AND rent_cents BETWEEN ? AND ? "
    "ORDER BY rent_cents LIMIT 20"
)
BULK = "bulk"


def seed(store: db.Store, n: int) -> int:
    n = max(1000, min(n, 300_000))
    rnd = random.Random(7)
    with store.lock:
        store.conn.execute("DELETE FROM units WHERE source = ?", (BULK,))
        store.conn.executemany(
            "INSERT OR IGNORE INTO units VALUES (?,?,?,?,?,?,?,?)",
            (
                (
                    rnd.choice(["HRB", "ELM", "MKT"]),
                    f"B{i}",
                    rnd.randint(0, 4),
                    rnd.randint(90_000, 450_000),
                    rnd.choice(["occupied", "occupied", "vacant", "notice"]),
                    "2026-12-01",
                    BULK,
                    f"{i:016x}",
                )
                for i in range(n)
            ),
        )
        store.conn.commit()
    return store.q("SELECT COUNT(*) AS n FROM units")[0]["n"]


def query(store: db.Store, indexed: bool, lo: int = 200_000, hi: int = 210_000) -> dict:
    with store.lock:
        if indexed:
            store.conn.execute(db.INDEX)
        else:
            store.conn.execute("DROP INDEX IF EXISTS idx_units_status_rent")
        store.conn.commit()
        # sqlite3 caches statements by text and never re-plans an EXPLAIN after CREATE/DROP INDEX.
        explain = f"EXPLAIN QUERY PLAN /* indexed={indexed} */ {SQL}"
        plan = [r["detail"] for r in store.conn.execute(explain, (lo, hi))]
        t = time.perf_counter()
        rows = [dict(r) for r in store.conn.execute(SQL, (lo, hi))]
        ms = (time.perf_counter() - t) * 1000
        total = store.conn.execute("SELECT COUNT(*) FROM units").fetchone()[0]
    return {
        "indexed": indexed,
        "rows_in_table": total,
        "returned": len(rows),
        "ms": round(ms, 3),
        "plan": plan,
        "sql": SQL,
    }
