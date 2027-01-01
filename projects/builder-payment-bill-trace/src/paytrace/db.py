"""One SQLite file and three ways into it. What each may write is refused by the database, not by our code.

This guards against a mistake in our own code and against a misled model. It does not guard against somebody
who owns the file.
"""

import json
import sqlite3
from pathlib import Path

from .reader import cents, fold

HERE = Path(__file__).parent
DUPLICATE_SQL = (HERE / "duplicate.sql").read_text()

_READING = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_TRANSACTION,
            sqlite3.SQLITE_RECURSIVE}
READER_MAY_INSERT = frozenset({"findings", "record"})
APPROVER_MAY_INSERT = frozenset({"approval", "record"})
RELEASER_MAY_INSERT = frozenset({"release", "paid_bill", "paid_line", "paid_use", "record"})


def _open(path, may_insert: frozenset) -> sqlite3.Connection:
    conn = sqlite3.connect(path, timeout=5, check_same_thread=False, isolation_level=None)
    conn.row_factory = sqlite3.Row

    def authorize(action, table, *_):
        if action in _READING or (action == sqlite3.SQLITE_INSERT and table in may_insert):
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    conn.set_authorizer(authorize)
    return conn


def open_reader(path):
    return _open(path, READER_MAY_INSERT)


def open_approver(path):
    return _open(path, APPROVER_MAY_INSERT)


def open_releaser(path):
    return _open(path, RELEASER_MAY_INSERT)


def create(path) -> sqlite3.Connection:
    """Setting up the lender's side of the story. Only used before the three connections are handed out."""
    conn = sqlite3.connect(path)
    conn.executescript((HERE / "schema.sql").read_text())
    return conn


def work_keys(lines: list[tuple[str, int]]) -> str:
    return json.dumps([[fold(text), amount] for text, amount in lines])


def add_paid(conn, loan_id: str, bill: dict, on: str, budget_line: str, used: int, paper: str = "",
             reading: dict | None = None, by_release: bool = False) -> None:
    """`bill` holds number, trade, place, from, to (ISO dates) and lines [(work, cents)]."""
    total = sum(c for _, c in bill["lines"])
    row = conn.execute(
        "INSERT INTO paid_bill (loan_id, number, trade_key, number_key, place_key, work_from, work_to, total_cents,"
        " paid_on, by_release, paper, reading) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (loan_id, bill["number"], fold(bill["trade"]), fold(bill["number"]), fold(bill["place"]), bill["from"],
         bill["to"], total, on, int(by_release), paper, json.dumps(reading)))
    for text, amount in bill["lines"]:
        conn.execute("INSERT INTO paid_line VALUES (?, ?, ?)", (row.lastrowid, fold(text), amount))
    conn.execute("INSERT INTO paid_use VALUES (?, ?, ?, ?)", (row.lastrowid, loan_id, budget_line, used))


def bill_facts(reading: dict) -> dict:
    return {"number": reading["number"]["value"], "trade": reading["tradesperson"]["value"],
            "place": reading["place_of_work"]["value"], "from": reading["work_from"]["value"],
            "to": reading["work_to"]["value"],
            "lines": [(line["work"], cents(line["amount"])) for line in reading["lines"]]}


def seed(conn, case: dict, prefix: str = "") -> None:
    loans = {"this": prefix + "here", "other": prefix + "other"}
    builder = prefix + case["builder"]
    conn.execute("INSERT INTO loan VALUES (?, ?, ?)", (loans["this"], builder, case["here"]))
    conn.execute("INSERT INTO loan VALUES (?, ?, ?)", (loans["other"], builder, case["other"]))
    for line, budget in case["budget"].items():
        conn.execute("INSERT INTO budget VALUES (?, ?, ?, ?)",
                     (loans["this"], line, budget, case["paid_before"][line]))
    for a, b, amount in case["signed"]:
        conn.execute("INSERT INTO signed_change VALUES (?, ?, ?, ?)", (loans["this"], a, b, amount))
    for entry in case["paid"]:
        facts = entry["facts"]
        bill = {**facts, "from": facts["from"].isoformat(), "to": facts["to"].isoformat()}
        add_paid(conn, loans[entry["house"]], bill, entry["on"].isoformat(), entry["line"], entry["used"],
                 entry.get("paper", {}).get("text", ""), entry.get("reading"))
    conn.commit()
