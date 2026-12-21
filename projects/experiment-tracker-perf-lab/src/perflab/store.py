"""The service under test: a small metric store for experiment runs (log points, read a series)."""

import sqlite3
import threading
from dataclasses import dataclass

SCHEMA = """
CREATE TABLE points (run_id INTEGER, metric TEXT, step INTEGER, value REAL);
"""
INDEX = "CREATE INDEX points_run_metric ON points (run_id, metric, step)"

VARIANTS = {
    "main": "Current code: index on (run, metric, step), batched writes.",
    "dropped-index": "Candidate: a migration drops the series index.",
    "rowwise-ingest": "Candidate: writes become one transaction per point.",
    "refactor-only": "Candidate: a refactor with the same behaviour.",
}

RUNS = 40
METRICS = ("loss", "acc", "lr", "grad_norm")
STEPS = 300


@dataclass
class Store:
    variant: str
    conn: sqlite3.Connection
    lock: threading.Lock

    def log_batch(self, run_id: int, metric: str, start: int, values: list[float]) -> int:
        rows = [(run_id, metric, start + i, v) for i, v in enumerate(values)]
        with self.lock:
            if self.variant == "rowwise-ingest":
                for r in rows:
                    self.conn.execute("INSERT INTO points VALUES (?,?,?,?)", r)
                    self.conn.commit()
                    self.conn.execute(
                        "SELECT count(*) FROM points WHERE run_id=?", (run_id,)
                    ).fetchone()
            else:
                self.conn.executemany("INSERT INTO points VALUES (?,?,?,?)", rows)
                self.conn.commit()
        return len(rows)

    def read_series(self, run_id: int, metric: str) -> list[tuple[int, float]]:
        with self.lock:
            cur = self.conn.execute(
                "SELECT step, value FROM points WHERE run_id=? AND metric=? ORDER BY step",
                (run_id, metric),
            )
            return cur.fetchall()


def build(variant: str) -> Store:
    if variant not in VARIANTS:
        raise ValueError(f"unknown variant {variant}")
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.executescript(SCHEMA)
    rows = [
        (r, m, s, ((r * 31 + s * 7 + len(m)) % 1000) / 1000)
        for r in range(RUNS)
        for m in METRICS
        for s in range(STEPS)
    ]
    conn.executemany("INSERT INTO points VALUES (?,?,?,?)", rows)
    if variant != "dropped-index":
        conn.execute(INDEX)
    conn.commit()
    return Store(variant, conn, threading.Lock())
