"""Read-only SQL guard. Model-written SQL is untrusted input.

Three layers: a text screen (one statement, no comments), SQLite's authorizer (only allow-listed
tables, columns and functions can be read, so aliases and sqlite_master tricks fail at prepare
time), and an execution budget (row cap plus a step limit that stops runaway joins).
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass

from .warehouse import SCHEMA

ROW_CAP = 200
STEP_BUDGET = 400_000
ALLOWED_FUNCS = {"count", "sum", "avg", "min", "max", "round", "substr", "coalesce", "abs",
                 "cast", "length", "lower", "upper", "date", "strftime", "nullif", "iif"}
_FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|replace|attach|detach|pragma|vacuum|reindex|"
    r"load_extension|truncate|grant|begin|commit|rollback|savepoint|explain)\b", re.I)


class GuardError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass
class QueryResult:
    sql: str
    columns: list[str]
    rows: list[list]
    truncated: bool


def screen(sql: str) -> str:
    s = (sql or "").strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:sql)?\s*|\s*```$", "", s, flags=re.I).strip()
    if s.endswith(";"):
        s = s[:-1].strip()
    if not s:
        raise GuardError("empty", "empty SQL")
    if ";" in s:
        raise GuardError("multi_statement", "only one statement is allowed")
    if "--" in s or "/*" in s:
        raise GuardError("comment", "SQL comments are not allowed")
    if not re.match(r"(?is)^\s*(select|with)\b", s):
        raise GuardError("not_select", "only SELECT queries are allowed")
    m = _FORBIDDEN.search(s)
    if m:
        raise GuardError("forbidden_keyword", f"'{m.group(1).lower()}' is not allowed")
    return s


def _authorizer(action, arg1, arg2, _db, _src):
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ:
        if arg1 in SCHEMA and (arg2 in SCHEMA[arg1] or arg2 == ""):
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    if action == sqlite3.SQLITE_FUNCTION:
        return sqlite3.SQLITE_OK if (arg2 or "").lower() in ALLOWED_FUNCS else sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_DENY


def run(con: sqlite3.Connection, sql: str) -> QueryResult:
    s = screen(sql)
    steps = [0]

    def budget():
        steps[0] += 1
        return 1 if steps[0] * 1000 > STEP_BUDGET else 0

    con.set_authorizer(_authorizer)
    con.set_progress_handler(budget, 1000)
    try:
        cur = con.execute(f"SELECT * FROM ({s}) LIMIT {ROW_CAP + 1}")
        rows = [list(r) for r in cur.fetchall()]
        cols = [d[0] for d in cur.description]
    except sqlite3.DatabaseError as e:
        msg = str(e)
        if "not authorized" in msg or "prohibited" in msg:
            raise GuardError("not_allowed", "touches a table, column or function outside the "
                                            "allow-list") from e
        if "interrupted" in msg:
            raise GuardError("too_expensive", "query exceeded the step budget") from e
        raise GuardError("sql_error", msg) from e
    finally:
        con.set_progress_handler(None, 0)
        con.set_authorizer(None)
    return QueryResult(s, cols, rows[:ROW_CAP], len(rows) > ROW_CAP)
