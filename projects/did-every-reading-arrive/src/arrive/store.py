"""The store side: PostgreSQL, one transaction per message, confirmations sent only after the commit."""

from collections import Counter
from dataclasses import dataclass

import psycopg

from arrive.clock import START, STEP

SCHEMA = """
DROP TABLE IF EXISTS readings;
CREATE TABLE readings (
    run text NOT NULL, truck int NOT NULL, seq int NOT NULL, taken_at time NOT NULL,
    PRIMARY KEY (run, truck, seq));
"""


def reset_schema(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA)


@dataclass
class Count:
    stored: int
    twice: int
    newest: int


def counts(conn: psycopg.Connection, run: str) -> dict[int, Count]:
    rows = conn.execute(
        "SELECT truck, count(DISTINCT seq), count(*) - count(DISTINCT seq), max(seq) FROM readings"
        " WHERE run = %s GROUP BY truck",
        [run],
    )
    return {truck: Count(stored, twice, newest) for truck, stored, twice, newest in rows}


def missing_ranges(conn: psycopg.Connection, run: str, truck: int, made: int) -> list[tuple[int, int]]:
    rows = conn.execute(
        """SELECT min(s), max(s) FROM (
              SELECT s, s - row_number() OVER (ORDER BY s) AS island FROM generate_series(1, %s::int) s
              WHERE NOT EXISTS (SELECT 1 FROM readings WHERE run = %s AND truck = %s AND seq = s)
            ) gaps GROUP BY island ORDER BY 1""",
        [made, run, truck],
    )
    return [(first, last) for first, last in rows]


def not_stored(conn: psycopg.Connection, run: str, truck: int, seqs: list[int]) -> int:
    return conn.execute(
        """SELECT count(*) FROM unnest(%s::int[]) s
            WHERE NOT EXISTS (SELECT 1 FROM readings WHERE run = %s AND truck = %s AND seq = s)""",
        [seqs, run, truck],
    ).fetchone()[0]


def every_fourth(run: str, truck: int, message: int) -> bool:
    return (message + truck) % 4 == 0


@dataclass
class Stats:
    refused: int = 0
    lost_confirmations: int = 0


class Receiver:
    def __init__(self, conn: psycopg.Connection, lose=every_fourth):
        self.conn = conn
        self.lose = lose
        self.messages: Counter = Counter()
        self._stats: dict[str, Stats] = {}

    def stats(self, run: str) -> Stats:
        return self._stats.setdefault(run, Stats())

    def write(self, run: str, truck: int, seqs: list[int]) -> int:
        with self.conn.transaction():
            return self.conn.execute(
                "INSERT INTO readings (run, truck, seq, taken_at)"
                " SELECT %s, %s, s, time '00:00' + (%s + (s - 1) * %s) * interval '1 second'"
                " FROM unnest(%s::int[]) s ON CONFLICT (run, truck, seq) DO NOTHING",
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
        self.conn.execute("DELETE FROM readings WHERE run = %s", [run])
        self._stats.pop(run, None)
        for key in [k for k in self.messages if k[0] == run]:
            del self.messages[key]
