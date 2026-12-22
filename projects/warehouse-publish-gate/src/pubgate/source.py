"""The operational database. SQLite stands in for Postgres on AWS; triggers write every change to a log."""

import random
import sqlite3

COLUMNS = {
    "creators": ["id", "handle", "email", "tier", "payout_usd"],
    "campaigns": ["id", "brand", "name", "budget_usd"],
    "posts": ["id", "campaign_id", "creator_id", "impressions", "engagements"],
    "orders": ["id", "post_id", "amount_usd"],
}


class Source:
    def __init__(self, seed: int = 7):
        self.rng = random.Random(seed)
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.now = 0
        self.columns = {t: list(c) for t, c in COLUMNS.items()}
        self.db.execute(
            "create table change_log (lsn integer primary key autoincrement, tbl text, op text,"
            " pk integer, row text, at integer)"
        )
        self.db.create_function("sim_now", 0, lambda: self.now)
        for table, cols in self.columns.items():
            self.db.execute(f"create table {table} (id integer primary key, {', '.join(cols[1:])})")
            self._triggers(table)
        self._seed()

    def _triggers(self, table: str) -> None:
        for op, ref in (("insert", "new"), ("update", "new"), ("delete", "old")):
            pairs = ", ".join(f"'{c}', {ref}.{c}" for c in self.columns[table])
            self.db.execute(f"drop trigger if exists {table}_{op}")
            self.db.execute(
                f"create trigger {table}_{op} after {op} on {table} begin "
                f"insert into change_log (tbl, op, pk, row, at) "
                f"values ('{table}', '{op}', {ref}.id, json_object({pairs}), sim_now()); end"
            )

    def _insert(self, table: str, *values) -> None:
        marks = ", ".join("?" * len(values))
        self.db.execute(f"insert into {table} ({', '.join(self.columns[table])}) values ({marks})", values)

    def _next_id(self, table: str) -> int:
        return self.db.execute(f"select coalesce(max(id), 0) + 1 from {table}").fetchone()[0]

    def _seed(self) -> None:
        handles = ["trail.mira", "cook.with.jo", "dev.plants", "ana.lifts", "sam.thrifts", "kit.and.cat",
                   "noor.skin", "leo.rides", "bea.bakes", "omar.builds", "ivy.reads", "paz.travels"]
        for i, handle in enumerate(handles, 1):
            tier = ("nano", "micro", "macro")[i % 3]
            self._insert("creators", i, handle, f"{handle}@example.com", tier, 400 * (i % 3 + 1) + 25 * i)
        for row in [(1, "Northwind Outfitters", "Autumn trail kit", 24000),
                    (2, "Lumen Skincare", "Winter barrier cream", 18000),
                    (3, "Copper Kettle", "Holiday table", 9000)]:
            self._insert("campaigns", *row)
        for i in range(1, 25):
            views = self.rng.randrange(4000, 90000)
            self._insert("posts", i, i % 3 + 1, i % 12 + 1, views, views * self.rng.randrange(2, 9) // 100)
        for i in range(1, 61):
            self._insert("orders", i, self.rng.randrange(1, 25), round(self.rng.uniform(18, 240), 2))
        self.db.commit()

    def renamed(self) -> bool:
        return "amount_cents" in self.columns["orders"]

    def _money(self, dollars: float):
        return round(dollars * 100) if self.renamed() else round(dollars, 2)

    def hour_of_activity(self) -> None:
        for _ in range(6):
            post = self.rng.randrange(1, 25)
            gain = self.rng.randrange(200, 3000)
            self.db.execute("update posts set impressions = impressions + ?, engagements = engagements + ?"
                            " where id = ?", (gain, gain // 20, post))
        for _ in range(8):
            self._insert("orders", self._next_id("orders"), self.rng.randrange(1, 25),
                         self._money(self.rng.uniform(18, 240)))
        cancelled = self.db.execute("select id from orders order by id desc limit 1 offset 10").fetchone()
        self.db.execute("delete from orders where id = ?", cancelled)
        self.now += 60
        self.db.commit()

    def bad_orders(self) -> None:
        self.now += 5
        self._insert("orders", self._next_id("orders"), 9999, self._money(5400.0))
        self._insert("orders", self._next_id("orders"), 3, self._money(-780.0))
        self.db.commit()

    def rename_amount_column(self) -> None:
        if self.renamed():
            return
        self.now += 5
        for op in ("insert", "update", "delete"):
            self.db.execute(f"drop trigger orders_{op}")
        self.db.execute("alter table orders rename column amount_usd to amount_cents")
        self.db.execute("update orders set amount_cents = cast(round(amount_cents * 100) as integer)")
        self.columns["orders"] = ["id", "post_id", "amount_cents"]
        self._triggers("orders")
        self.db.commit()

    def changes(self, table: str, after_lsn: int) -> list[tuple]:
        return self.db.execute("select lsn, op, pk, row, at from change_log where tbl = ? and lsn > ? order by lsn",
                               (table, after_lsn)).fetchall()
