"""Stand-in for the administrator's claim system: another database, reached only through these calls.

Like many older systems it takes no request key and saves whatever it is sent, twice if asked twice.
"""
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path


class NoReply(Exception):
    """The caller waited and heard nothing. It cannot tell whether the write was saved."""


def _db() -> sqlite3.Connection:
    c = sqlite3.connect(Path(os.environ.get("DATA_DIR", "/tmp/claimworker")) / "administrator.db", isolation_level=None)
    c.row_factory = sqlite3.Row
    return c


def reset() -> None:
    with closing(_db()) as c:
        c.executescript("""DROP TABLE IF EXISTS authorizations;
            CREATE TABLE authorizations (id INTEGER PRIMARY KEY, contract TEXT NOT NULL, repair_order TEXT NOT NULL,
              parts TEXT NOT NULL, total INTEGER NOT NULL CHECK (total > 0));""")


def _row(r: sqlite3.Row) -> dict:
    return {"number": f"A-{41200 + r['id']}", "contract": r["contract"], "repair_order": r["repair_order"],
            "parts": json.loads(r["parts"]), "total": r["total"]}


def create(contract: str, repair_order: str, parts: list[str], total: int, fault: str = "none") -> str:
    if fault == "not_saved":
        raise NoReply
    with closing(_db()) as c:
        new = c.execute("INSERT INTO authorizations (contract, repair_order, parts, total) VALUES (?,?,?,?) RETURNING *",
                        (contract, repair_order, json.dumps(parts), total)).fetchone()
    if fault == "lost_reply":
        raise NoReply
    return _row(new)["number"]


def find(contract: str | None, repair_order: str | None) -> list[dict]:
    with closing(_db()) as c:
        return [_row(r) for r in c.execute("SELECT * FROM authorizations WHERE contract = ? AND repair_order = ? "
                                           "ORDER BY id", (contract, repair_order))]


def all_rows() -> list[dict]:
    with closing(_db()) as c:
        return [_row(r) for r in c.execute("SELECT * FROM authorizations ORDER BY id")]
