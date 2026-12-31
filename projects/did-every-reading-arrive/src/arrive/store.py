"""The store side: PostgreSQL, one transaction per message, confirmations sent only after the commit."""

from collections import Counter
from dataclasses import dataclass

import psycopg

from arrive.clock import START, STEP

# Two tables that differ in one thing: the first has the unique key (run, truck, seq).
SCHEMA = """
DROP TABLE IF EXISTS readings_once, readings_all;
CREATE TABLE readings_once (
    run text NOT NULL, truck int NOT NULL, seq int NOT NULL, taken_at time NOT NULL,
    PRIMARY KEY (run, truck, seq));
CREATE TABLE readings_all (run text NOT NULL, truck int NOT NULL, seq int NOT NULL, taken_at time NOT NULL);
CREATE INDEX ON readings_all (run, truck, seq);
"""


def table(once: bool) -> str:
    return "readings_once" if once else "readings_all"


def reset_schema(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA)


@dataclass
class Count:
    stored: int
    twice: int
    newest: int


def counts(conn: psycopg.Connection, run: str, once: bool) -> dict[int, Count]:
    rows = conn.execute(
        f"SELECT truck, count(DISTINCT seq), count(*) - count(DISTINCT seq), max(seq) FROM {table(once)}"
        " WHERE run = %s GROUP BY truck",
        [run],
    )
    return {truck: Count(stored, twice, newest) for truck, stored, twice, newest in rows}


def missing_ranges(conn: psycopg.Connection, run: str, truck: int, made: int, once: bool) -> list[tuple[int, int]]:
    rows = conn.execute(
        f"""SELECT min(s), max(s) FROM (
              SELECT s, s - row_number() OVER (ORDER BY s) AS island FROM generate_series(1, %s::int) s
              WHERE NOT EXISTS (SELECT 1 FROM {table(once)} WHERE run = %s AND truck = %s AND seq = s)
            ) gaps GROUP BY island ORDER BY 1""",
        [made, run, truck],
    )
    return [(first, last) for first, last in rows]


def not_stored(conn: psycopg.Connection, run: str, truck: int, seqs: list[int], once: bool) -> int:
    return conn.execute(
        f"""SELECT count(*) FROM unnest(%s::int[]) s
            WHERE NOT EXISTS (SELECT 1 FROM {table(once)} WHERE run = %s AND truck = %s AND seq = s)""",
        [seqs, run, truck],
    ).fetchone()[0]


def every_fourth(run: str, truck: int, message: int) -> bool:
    return (message + truck) % 4 == 0


@dataclass
class Stats:
    refused: int = 0
    lost_confirmations: int = 0


class Receiver:
    def __init__(self, conn: psycopg.Connection, once: bool = True, lose=every_fourth):
        self.conn = conn
        self.once = once
        self.lose = lose
        self.settings: dict[str, bool] = {}
        self.messages: Counter = Counter()
        self._stats: dict[str, Stats] = {}

    def open(self, run: str, once: bool) -> None:
        self.settings[run] = once

    def stats(self, run: str) -> Stats:
        return self._stats.setdefault(run, Stats())

    def write(self, run: str, truck: int, seqs: list[int]) -> int:
        once = self.settings.get(run, self.once)
        on_conflict = " ON CONFLICT (run, truck, seq) DO NOTHING" if once else ""
        with self.conn.transaction():
            return self.conn.execute(
                f"INSERT INTO {table(once)} (run, truck, seq, taken_at)"
                " SELECT %s, %s, s, time '00:00' + (%s + (s - 1) * %s) * interval '1 second'"
                f" FROM unnest(%s::int[]) s{on_conflict}",
                [run, truck, START, STEP, seqs],
            ).rowcount

    def receive(self, run: str, truck: int, seqs: list[int]) -> list[int] | None:
        """Store one message. Returns the confirmed numbers, or None when the truck hears nothing."""
        self.messages[run, truck] += 1
        try:
            stored = self.write(run, truck, seqs)
        except psycopg.Error:
            return None
        self.stats(run).refused += len(seqs) - stored
        if self.lose(run, truck, self.messages[run, truck]):
            self.stats(run).lost_confirmations += 1
            return None
        return seqs

    def forget(self, run: str) -> None:
        for name in ("readings_once", "readings_all"):
            self.conn.execute(f"DELETE FROM {name} WHERE run = %s", [run])
        self.settings.pop(run, None)
        self._stats.pop(run, None)
        for key in [k for k in self.messages if k[0] == run]:
            del self.messages[key]
