"""Runs the old page's query and each new procedure's query over the same rows in SQLite."""

import re
import sqlite3
from pathlib import Path

from .data import COLUMNS, TODAY, physicians

SQL_DIR = Path(__file__).parent / "sql"
LEGACY_CFM = Path(__file__).parent / "legacy" / "physician_search.cfm"
DEFAULT_SORT = "p.last_name, p.first_name, p.id"


def connect():
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript((SQL_DIR / "schema.sql").read_text())
    rows, licenses = physicians()
    db.executemany(f"INSERT INTO physician VALUES ({','.join('?' * len(COLUMNS))})", rows)
    db.executemany("INSERT INTO state_license VALUES (?, ?)", licenses)
    return db


def procedure_text(draft):
    return (SQL_DIR / f"{draft}.sql").read_text()


def query_of(draft):
    """The SELECT inside a procedure file, with @name parameters rewritten to :name."""
    text = procedure_text(draft)
    marked = re.search(r"-- query:start\n(.*?);\s*-- query:end", text, re.DOTALL)
    if marked:
        query = marked.group(1)
    else:
        literal = re.search(r"DECLARE @sql NVARCHAR\(MAX\) = N'((?:[^']|'')*)'\s*\+\s*@sort", text).group(1)
        query = literal.replace("''", "'") + DEFAULT_SORT
    return re.sub(r"@(\w+)", r":\1", query)


def params(search):
    return {"specialty": search.get("specialty") or None, "state": search.get("state") or None,
            "available_by": search.get("available_by"), "sponsor_visa": int(bool(search.get("sponsor_visa"))),
            "today": TODAY}


def run_new(db, draft, search):
    return [dict(r) for r in db.execute(query_of(draft), params(search))]


def run_legacy(db, search):
    """The query physician_search.cfm builds, with values bound here instead of pasted into the text."""
    p = params(search)
    where = ["p.opt_out_flag = 'N'"]
    if p["specialty"]:
        where.append("p.specialty = :specialty")
    if p["state"]:
        where.append("(p.home_state = :state OR EXISTS (SELECT 1 FROM state_license l "
                     "WHERE l.physician_id = p.id AND l.state = :state))")
    if p["available_by"]:
        where.append("(p.finish_year IS NULL OR p.finish_year <= :available_by)")
    if not p["sponsor_visa"]:
        where.append("p.needs_visa = 0")
    sql = ("SELECT p.id, p.last_name, p.first_name, p.degree, p.specialty, p.stage, p.finish_year, p.home_state, "
           f"p.needs_visa FROM physician p WHERE {' AND '.join(where)} ORDER BY {DEFAULT_SORT}")
    return [dict(r) for r in db.execute(sql, p)]
