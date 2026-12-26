"""Loads a log from CSV into its own in-memory SQLite database and runs one read-only query on it."""
import csv
import io
import re
import sqlite3
import time
from dataclasses import dataclass

NAME = re.compile(r"[A-Za-z_]\w{0,40}$")
# No leading zero and no more than 15 digits, so that "0012" and long ids stay text.
NUMBER = re.compile(r"-?(0|[1-9]\d{0,14})(\.\d{1,6})?")
MAX_ROWS = 400
MAX_RESULT = 1000
STEPS = 2_000_000


class BadLog(ValueError):
    pass


class OutOfTime(Exception):
    pass


@dataclass(frozen=True)
class Result:
    columns: tuple[str, ...] = ()
    rows: tuple[tuple[str, ...], ...] = ()
    error: str = ""


def read_csv(text: str, where: str) -> tuple[list[str], list[list[str]]]:
    lines = [r for r in csv.reader(io.StringIO(text.strip())) if r]
    if not lines:
        raise BadLog(f"{where}: the log is empty. The first line must hold the column names.")
    head = [c.strip() for c in lines[0]]
    for c in head:
        if not NAME.match(c):
            raise BadLog(f"{where}: “{c[:40]}” cannot be a column name. Use letters, digits and _.")
    if len({c.lower() for c in head}) != len(head):
        raise BadLog(f"{where}: two columns have the same name.")
    if len(head) > 20:
        raise BadLog(f"{where}: at most 20 columns.")
    rows = [[c.strip() for c in r] for r in lines[1:]]
    if len(rows) > MAX_ROWS:
        raise BadLog(f"{where}: {len(rows)} lines. This bench takes up to {MAX_ROWS} per log.")
    for i, r in enumerate(rows, 2):
        if len(r) != len(head):
            raise BadLog(f"{where}: line {i} has {len(r)} values, the header has {len(head)}.")
    return head, rows


def to_csv(head: list[str], rows: list[list[str]]) -> str:
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows([head, *rows])
    return out.getvalue().strip()


def show(v: object) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)[:200]


def brief(message: str) -> str:
    return message if len(message) <= 160 else message[:120] + " ... " + message[-30:]


READ_ONLY = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}


def _guard(action, arg1, arg2, db, trigger):
    if action not in READ_ONLY or (action == sqlite3.SQLITE_FUNCTION and str(arg2).lower() == "load_extension"):
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_OK


class Log:
    def __init__(self, table: str, head: list[str], rows: list[list[str]], deadline: float | None = None):
        self.head, self.rows, self.deadline = head, rows, deadline
        self.db = sqlite3.connect(":memory:")
        kinds = ["NUMERIC" if rows and all(NUMBER.fullmatch(r[i]) for r in rows) else "TEXT" for i in range(len(head))]
        self.db.execute(f'CREATE TABLE "{table}" (' + ", ".join(f'"{c}" {k}' for c, k in zip(head, kinds)) + ")")
        self.db.executemany(f'INSERT INTO "{table}" VALUES ({",".join("?" * len(head))})', rows)
        self.db.commit()
        self.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 200_000)
        self.db.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
        self.db.set_authorizer(_guard)
        self.seen: dict[str, Result] = {}

    def run(self, sql: str) -> Result:
        if sql not in self.seen:
            self.seen[sql] = self._run(sql)
        return self.seen[sql]

    def _run(self, sql: str) -> Result:
        if self.deadline and time.monotonic() > self.deadline:
            raise OutOfTime
        steps = 0

        def tick():
            nonlocal steps
            steps += 10_000
            return steps > STEPS or bool(self.deadline and time.monotonic() > self.deadline)

        self.db.set_progress_handler(tick, 10_000)
        try:
            cur = self.db.execute(sql)
            if cur.description is None:
                return Result(error="This is not a query that returns rows.")
            rows = cur.fetchmany(MAX_RESULT + 1)
            if len(rows) > MAX_RESULT:
                return Result(error=f"The query returns more than {MAX_RESULT} rows.")
            return Result(tuple(d[0] for d in cur.description), tuple(tuple(show(v) for v in r) for r in rows))
        except sqlite3.OperationalError as e:
            if "interrupted" in str(e):
                if self.deadline and time.monotonic() > self.deadline:
                    raise OutOfTime from None
                return Result(error="The query runs too long.")
            return Result(error=brief(str(e)))
        except (sqlite3.Error, sqlite3.Warning, ValueError) as e:
            text = str(e)
            return Result(error="Only reading is allowed here." if "not authorized" in text else brief(text))

    def close(self) -> None:
        self.db.close()
