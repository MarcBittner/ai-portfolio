"""Runs believed.sql over the exports and hands the ranked claims to the rule table."""

from __future__ import annotations

from pathlib import Path

import duckdb

from .exports import TABLES, load, rows
from .rules import Decision, decide

SQL = (Path(__file__).resolve().parent / "believed.sql").read_text()


class Book:
    """The claims of one set of exports, in an in-memory DuckDB."""

    def __init__(self, data: dict | None = None):
        self.data = data or load()
        self.tables = rows(self.data)

    def claims(self, setting: str, firm: str = "", extra: dict[str, list[dict]] | None = None) -> list[dict]:
        db = duckdb.connect(config={"threads": 1, "memory_limit": "64MB"})
        try:
            for name, columns in TABLES.items():
                db.execute(f"CREATE TABLE {name} ({columns})")
                names = [c.split()[0] for c in columns.split(", ")]
                values = [[r.get(n) for n in names] for r in self.tables[name] + (extra or {}).get(name, [])]
                if values:
                    # One statement per table: a row at a time is a hundred times slower.
                    marks = "(" + ", ".join("?" * len(names)) + ")"
                    db.execute(f"INSERT INTO {name} VALUES " + ", ".join([marks] * len(values)),
                               [v for row in values for v in row])
            cursor = db.execute(SQL, {"setting": setting, "firm": firm})
            header = [c[0] for c in cursor.description]
            return [dict(zip(header, row, strict=True)) for row in cursor.fetchall()]
        finally:
            db.close()

    def decide_all(self, setting: str, firms: list[str]) -> dict[str, Decision]:
        by_firm: dict[str, list[dict]] = {f: [] for f in firms}
        for claim in self.claims(setting):
            if claim["firm_id"] in by_firm:
                by_firm[claim["firm_id"]].append(claim)
        return {firm: decide(claims) for firm, claims in by_firm.items()}
