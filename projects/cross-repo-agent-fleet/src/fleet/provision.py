from __future__ import annotations

import hashlib
import sqlite3
import tempfile
import time
from pathlib import Path

from fleet.seed import API_MIGRATION_1

MIGRATIONS = [API_MIGRATION_1, "ALTER TABLE orders ADD COLUMN lot_number TEXT;\n"]
FAULTS = {"none", "dropped_row", "leaky_scope"}
PRODUCTS = ["PVC resin", "Nitrile latex", "Polypropylene", "EPDM rubber", "Carbon black"]


def _digest(rows: list[tuple]) -> str:
    return hashlib.sha256(repr(rows).encode()).hexdigest()[:16]


def _scoped_read(db: sqlite3.Connection, tenant: str, order_id: int, fault: str) -> list[tuple]:
    sql = "SELECT id, tenant_id FROM orders WHERE id = ?" if fault == "leaky_scope" else (
        "SELECT id, tenant_id FROM orders WHERE tenant_id = ? AND id = ?")
    args = (order_id,) if fault == "leaky_scope" else (tenant, order_id)
    return db.execute(sql, args).fetchall()


def provision(fault: str = "none", rows: int = 400) -> dict:
    if fault not in FAULTS:
        raise ValueError(f"unknown fault {fault}")
    t0 = time.monotonic()
    steps: list[dict] = []

    def step(name: str, what: str, ok: bool, expected: str, actual: str) -> bool:
        steps.append({"step": name, "does": what, "proven": ok, "expected": expected, "actual": actual,
                      "t_ms": int((time.monotonic() - t0) * 1000)})
        return ok

    with tempfile.TemporaryDirectory(prefix="region-") as d:
        us, eu = (sqlite3.connect(Path(d) / f"{r}.db") for r in ("us-east", "eu-west"))
        for m in MIGRATIONS:
            us.executescript(m)
        data = [(i, "acme" if i % 2 else "globex", PRODUCTS[i % 5], 100 + i, f"L-{i % 40:03d}" if i % 3 else None)
                for i in range(1, rows + 1)]
        us.executemany("INSERT INTO orders VALUES (?,?,?,?,?)", [(i, t, p, q, lot) for i, t, p, q, lot in data])
        us.commit()
        steps.append({"step": "source", "does": f"region us-east holds {rows} orders for two tenants",
                      "proven": True, "expected": "-", "actual": f"{rows} rows", "t_ms": 0})

        for m in MIGRATIONS:
            eu.executescript(m)
        cols = [r[1] for r in eu.execute("PRAGMA table_info(orders)")]
        ok = step("schema", "create region eu-west and apply the migrations in order",
                  cols == ["id", "tenant_id", "product", "qty_kg", "lot_number"],
                  "id, tenant_id, product, qty_kg, lot_number", ", ".join(cols))

        eu.execute("CREATE TABLE tenants (id TEXT PRIMARY KEY, region TEXT NOT NULL)")
        eu.execute("INSERT INTO tenants VALUES ('acme', 'eu-west')")
        back = eu.execute("SELECT id, region FROM tenants WHERE id = 'acme'").fetchall()
        ok &= step("tenant", "register tenant acme in eu-west, then read it back", back == [("acme", "eu-west")],
                   "[('acme', 'eu-west')]", str(back))

        src = us.execute("SELECT * FROM orders WHERE tenant_id = 'acme' ORDER BY id").fetchall()
        sent = [r for r in src if not (fault == "dropped_row" and r[0] == 17)]
        eu.executemany("INSERT INTO orders VALUES (?,?,?,?,?)", sent)
        eu.commit()
        got = eu.execute("SELECT * FROM orders WHERE tenant_id = 'acme' ORDER BY id").fetchall()
        ok &= step("migrate", "copy acme's orders from us-east to eu-west, then compare count and checksum",
                   len(got) == len(src) and _digest(got) == _digest(src),
                   f"{len(src)} rows, checksum {_digest(src)}", f"{len(got)} rows, checksum {_digest(got)}")

        eu.execute("INSERT INTO orders VALUES (100001, 'globex', 'Carbon black', 1, NULL)")
        leak = _scoped_read(eu, "acme", 100001, fault)
        ok &= step("isolation", "as tenant acme, ask for tenant globex's order by id", not leak,
                   "0 rows", f"{len(leak)} row(s)")

        n = eu.execute("SELECT COUNT(*) FROM orders WHERE tenant_id = 'acme' AND lot_number IS NOT NULL").fetchone()[0]
        n_src = sum(1 for r in src if r[4] is not None)
        ok &= step("traceability", "count acme's orders that carry a lot number on both sides", n == n_src,
                   str(n_src), str(n))

    return {"fault": fault, "steps": steps, "status": "live" if ok else "held back",
            "reason": "every step proven; traffic may move" if ok else
            "a step is unproven: " + ", ".join(s["step"] for s in steps if not s["proven"]) + "; no traffic moved",
            "total_ms": int((time.monotonic() - t0) * 1000)}
