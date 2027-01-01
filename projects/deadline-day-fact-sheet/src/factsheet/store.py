"""The database file, and the three kinds of reader connection.

A reader's connection asks SQLite's authorizer for every table and column a statement wants to
read, and a table that is not on the reader's list refuses the whole statement.
"""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

HERE = Path(__file__).parent

READERS = {
    "scout": frozenset({"claim_shared", "claim_release"}),
    "coach": frozenset({"claim_shared", "claim_release", "claim_limit"}),
    "doctor": frozenset({"claim_shared", "claim_release", "claim_limit", "claim_medical"}),
}
RAW_TABLE = {"medical_release": "raw_release", "medical_to_coach": "raw_limit", "treatment_log": "raw_medical"}
NOT_CLAIMS = {"camera_arrivals"}
ALLOWED_ACTIONS = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}


def sql(name):
    return (HERE / "sql" / f"{name}.sql").read_text()


def statements(text):
    part = ""
    for line in text.splitlines(keepends=True):
        part += line
        if sqlite3.complete_statement(part):
            yield part
            part = ""


def read_files(folder=HERE / "files"):
    return {p.stem: p.read_text() for p in sorted(folder.glob("*.json")) if p.stem not in NOT_CLAIMS}


class Store:
    def __init__(self, path):
        self.path = Path(path)

    @classmethod
    def build(cls, path, files=None):
        path = Path(path)
        path.unlink(missing_ok=True)
        store = cls(path)
        con = sqlite3.connect(path)
        con.executescript("PRAGMA synchronous=OFF;" + sql("schema"))
        for name, content in (files or read_files()).items():
            table = RAW_TABLE.get(name, "raw_shared")
            con.execute(f"INSERT INTO {table} VALUES (?, ?, ?)", (name, json.loads(content)["received"], content))
        for turn in ("turn_shared", "turn_limit", "turn_medical"):
            for statement in statements(sql(turn)):
                con.execute(statement)
        con.commit()
        con.close()
        return store

    def set_medical(self, content):
        """Replaces the medical record, by the same file and the same SQL as at the start."""
        con = sqlite3.connect(self.path)
        with con:
            con.execute("PRAGMA synchronous=OFF")
            con.execute("DELETE FROM raw_medical")
            con.execute("DELETE FROM claim_medical")
            con.execute("INSERT INTO raw_medical VALUES ('treatment_log', ?, ?)",
                        (json.loads(content)["received"], content))
            for statement in statements(sql("turn_medical")):
                con.execute(statement)
        con.close()

    def write(self, statement, params=()):
        con = sqlite3.connect(self.path)
        with con:
            con.execute(statement, params)
        con.close()

    @contextmanager
    def reader(self, reader, reads=None):
        """A read-only connection for one reader. `reads` collects the (table, column) pairs asked for."""
        tables = READERS[reader]

        def authorize(action, table, column, _db, _view):
            if action == sqlite3.SQLITE_READ and table in tables:
                if reads is not None and column:
                    reads.add((table, column))
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_OK if action in ALLOWED_ACTIONS else sqlite3.SQLITE_DENY

        con = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True, cached_statements=0)
        con.row_factory = sqlite3.Row
        con.set_authorizer(authorize)
        try:
            yield con
        finally:
            con.close()
