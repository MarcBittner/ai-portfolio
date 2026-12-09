"""One run: seed Postgres, copy, change data, sync with the chosen defect, reconcile."""

from __future__ import annotations

import random
from pathlib import Path

from . import diagnose as dx
from .decode import lsn_int, parse
from .pg import Cluster
from .reconcile import evidence, reconcile
from .warehouse import Loader

SCENARIOS = {
    "healthy": ("Correct loader", {}),
    "deletes_dropped": ("Loader ignores deletes", {"skip_deletes": True}),
    "replay_duplicated": ("Crash before acknowledging a batch", {"append_inserts": True}),
    "toast_nulled": ("Large values lost on update", {"null_unchanged": True}),
    "column_not_replicated": ("Column added upstream", {"pinned_columns": True}),
}
SLOT = "colsync"


def long_note(rng: random.Random) -> str:
    return "".join(rng.choice("abcdefghijklmnopqrstuvwxyz0123456789 '") for _ in range(2600))


def seed(con, rng: random.Random, n: int = 600) -> None:
    con.execute("SELECT pg_drop_replication_slot(slot_name) FROM pg_replication_slots "
                "WHERE slot_name = %s", (SLOT,))
    con.execute("DROP TABLE IF EXISTS orders")
    con.execute("CREATE TABLE orders (id bigint PRIMARY KEY, customer_id bigint NOT NULL, "
                "status text NOT NULL, region text NOT NULL, amount_cents bigint NOT NULL, "
                "note text)")
    # EXTERNAL keeps long notes out of line, which is what makes UPDATEs omit them.
    con.execute("ALTER TABLE orders ALTER COLUMN note SET STORAGE EXTERNAL")
    for i in range(1, n + 1):
        insert(con, rng, i, note=long_note(rng) if i % 10 == 0 else f"order {i}")
    con.execute("SELECT pg_create_logical_replication_slot(%s, 'test_decoding')", (SLOT,))


def insert(con, rng: random.Random, i: int, note: str) -> None:
    con.execute(
        "INSERT INTO orders (id, customer_id, status, region, amount_cents, note) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (i, rng.randint(1, 40), rng.choice(["paid", "paid", "pending", "refunded"]),
         rng.choice(["amer", "emea", "apac"]), rng.randint(500, 90000), note))


def source_rows(con) -> list[dict]:
    return con.execute("SELECT * FROM orders ORDER BY id").fetchall()


def workload(con, rng: random.Random, first_new: int, add_column: bool) -> None:
    for i in range(first_new, first_new + 40):
        insert(con, rng, i, note=f"order {i}")
    con.execute("UPDATE orders SET status = 'paid' WHERE id % 20 = 0 OR id % 37 = 0")
    con.execute("DELETE FROM orders WHERE id % 53 = 0")
    if add_column:
        con.execute("ALTER TABLE orders ADD COLUMN discount_cents bigint")
        con.execute("UPDATE orders SET discount_cents = amount_cents / 10 WHERE id % 7 = 0")


def pending_changes(con) -> tuple[list, str | None]:
    # Peek then advance, so a crash between the two redelivers the batch.
    rows = con.execute("SELECT lsn::text, data FROM pg_logical_slot_peek_changes(%s, NULL, NULL)",
                       (SLOT,)).fetchall()
    changes = [c for r in rows if (c := parse(lsn_int(r["lsn"]), r["data"]))]
    return changes, rows[-1]["lsn"] if rows else None


def acknowledge(con, lsn: str) -> None:
    con.execute("SELECT pg_replication_slot_advance(%s, %s::pg_lsn)", (SLOT, lsn))


class Run:
    def __init__(self, cluster: Cluster, root: Path, scenario: str, run_id: int):
        self.cluster, self.root, self.scenario, self.id = cluster, root, scenario, run_id
        self.audit: list[str] = []

    def execute(self) -> dict:
        _, flags = SCENARIOS[self.scenario]
        rng = random.Random(7)
        with self.cluster.connect() as con:
            seed(con, rng)
            self.loader = Loader(self.root / f"run-{self.id}", **flags)
            now = con.execute("SELECT pg_current_wal_lsn()::text AS l").fetchone()["l"]
            # The next change record starts at the current position, hence the - 1.
            self.loader.snapshot(source_rows(con), lsn_int(now) - 1)
            workload(con, rng, 601, add_column=self.scenario in ("column_not_replicated",
                                                                  "healthy"))
            changes, last = pending_changes(con)
            self.loader.apply(changes)
            # Every scenario crashes here once: only the loader's idempotence differs.
            again, last = pending_changes(con)
            self.loader.apply(again)
            acknowledge(con, last)
            return self.check(con)

    def check(self, con) -> dict:
        self.report = reconcile(source_rows(con), self.loader.rows())
        self.items = evidence(self.report, self.loader.log)
        return {"run_id": self.id, "scenario": self.scenario,
                "title": SCENARIOS[self.scenario][0], "report": self.report,
                "evidence": self.items, "log": self.loader.log,
                "snapshots": self.loader.snapshots}

    def repair(self) -> dict:
        cause = dx.verdict(self.report)
        with self.cluster.connect() as con:
            self.loader = Loader(self.root / f"run-{self.id}-repaired")
            changes, last = pending_changes(con)
            now = con.execute("SELECT pg_current_wal_lsn()::text AS l").fetchone()["l"]
            self.loader.snapshot(source_rows(con), lsn_int(now) - 1)
            if last:
                acknowledge(con, last)
            self.audit.append(f"run {self.id}: approved repair for {cause}; recopied the table")
            out = self.check(con)
        out["audit"] = self.audit
        return out
