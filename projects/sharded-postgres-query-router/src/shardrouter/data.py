"""Synthetic order data, a hash-sharded cluster of SQLite databases and the unsharded oracle.

SQLite stands in for Postgres here so the demo runs in 256 MB; the SQL used is the common subset.
Shard counts are powers of two so a 2 -> 4 reshard moves half of each shard's customers."""

from __future__ import annotations

import random
import sqlite3
import threading
from functools import cache

SHARD_KEY = "customer_id"
SHARDED = ("customers", "orders")
REPLICATED = ("regions",)
KNOWN_TABLES = {"customers", "orders", "regions"}
REGIONS = {"NA": "americas", "LATAM": "americas", "EU": "emea", "APAC": "apac"}

SCHEMA = """
CREATE TABLE customers (customer_id INTEGER PRIMARY KEY, name TEXT, tier TEXT, region TEXT);
CREATE TABLE orders (order_id INTEGER PRIMARY KEY, customer_id INTEGER, region TEXT,
                     amount INTEGER, status TEXT, created_at TEXT);
CREATE TABLE regions (region TEXT PRIMARY KEY, team TEXT);
"""
SCHEMA_TEXT = (
    "customers(customer_id INT PK, name TEXT, tier TEXT free|pro|team, region TEXT)\n"
    "orders(order_id INT PK, customer_id INT, region TEXT NA|EU|APAC|LATAM, amount INT cents, "
    "status TEXT paid|pending|refunded, created_at TEXT 'YYYY-MM-DD')\n"
    "regions(region TEXT PK, team TEXT)  -- tiny table copied to every shard"
)


def shard_of(key: int, n: int) -> int:
    return ((int(key) * 2654435761) & 0xFFFFFFFF) % n


@cache
def rows() -> dict[str, list[tuple]]:
    rnd = random.Random(20261208)
    names = ["Ada", "Bo", "Cy", "Di", "Eli", "Fay", "Gus", "Hal", "Ivy", "Jo"]
    customers = [(1000 + i, f"{rnd.choice(names)}-{i}", rnd.choice(["free", "pro", "pro", "team"]),
                  rnd.choice(list(REGIONS))) for i in range(400)]
    orders = []
    for oid in range(1, 6001):
        cid = 1000 + int(rnd.random() ** 1.6 * 400)
        orders.append((oid, cid, rnd.choice(list(REGIONS)), rnd.randint(500, 120000),
                       rnd.choices(["paid", "pending", "refunded"], [80, 15, 5])[0],
                       f"2026-{rnd.randint(1, 10):02d}-{rnd.randint(1, 28):02d}"))
    return {"customers": customers, "orders": orders, "regions": list(REGIONS.items())}


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:", check_same_thread=False)
    con.executescript(SCHEMA)
    return con


def load(con: sqlite3.Connection, data: dict[str, list[tuple]]) -> None:
    for table, rs in data.items():
        if rs:
            con.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * len(rs[0]))})", rs)
    con.commit()


def partition(n: int) -> list[dict[str, list[tuple]]]:
    data = rows()
    parts = [{"customers": [], "orders": [], "regions": list(data["regions"])} for _ in range(n)]
    for t in SHARDED:
        for r in data[t]:
            key = r[0] if t == "customers" else r[1]
            parts[shard_of(key, n)][t].append(r)
    return parts


class Cluster:
    def __init__(self, n: int):
        self.n = n
        self.lock = threading.Lock()
        self.shards = []
        for part in partition(n):
            con = connect()
            load(con, part)
            self.shards.append(con)
        self.oracle = connect()
        load(self.oracle, rows())

    def run(self, con: sqlite3.Connection, sql: str) -> tuple[list[str], list[tuple]]:
        with self.lock:
            cur = con.execute(sql)
            return [d[0] for d in cur.description], cur.fetchall()


@cache
def cluster(n: int) -> Cluster:
    if n not in (2, 4, 8):
        raise ValueError("shard count must be 2, 4 or 8")
    return Cluster(n)
