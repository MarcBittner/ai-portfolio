"""SQLite run registry and the regression-case table."""

import json
import os
import sqlite3
import threading
import time

from .data import BASE_CASES, Case, regression_case

DB_PATH = os.environ.get("DB_PATH", "/tmp/eligibility_lab.db")
_lock = threading.Lock()


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("create table if not exists runs(id integer primary key autoincrement, candidate text, "
              "accuracy real, gate_passed integer, report text, created real)")
    c.execute("create table if not exists regression(case_id text primary key, src_id text unique, "
              "cluster text, created real)")
    return c


def save_run(report: dict, gate_passed: bool) -> int:
    with _lock, _conn() as c:
        cur = c.execute("insert into runs(candidate, accuracy, gate_passed, report, created) "
                        "values(?,?,?,?,?)", (report["candidate"], report["accuracy"],
                                              int(gate_passed), json.dumps(report), time.time()))
        return cur.lastrowid


def list_runs(limit: int = 30) -> list[dict]:
    with _lock, _conn() as c:
        rows = c.execute("select id, candidate, accuracy, gate_passed, created from runs "
                         "order by id desc limit ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def get_run(run_id: int) -> dict | None:
    with _lock, _conn() as c:
        r = c.execute("select report from runs where id=?", (run_id,)).fetchone()
    return json.loads(r["report"]) if r else None


def add_regression(src: Case, cluster: str) -> tuple[Case, bool]:
    with _lock, _conn() as c:
        have = c.execute("select case_id from regression where src_id=?", (src.id,)).fetchone()
        if have:
            return regression_case(src, int(have["case_id"][1:]), cluster), False
        n = (c.execute("select count(*) from regression").fetchone()[0]) + 1
        c.execute("insert into regression(case_id, src_id, cluster, created) values(?,?,?,?)",
                  (f"X{n:03d}", src.id, cluster, time.time()))
        return regression_case(src, n, cluster), True


def regression_cases() -> list[Case]:
    by_id = {c.id: c for c in BASE_CASES}
    with _lock, _conn() as c:
        rows = c.execute("select case_id, src_id, cluster from regression order by case_id").fetchall()
    return [regression_case(by_id[r["src_id"]], int(r["case_id"][1:]), r["cluster"]) for r in rows]


def all_cases() -> list[Case]:
    return [*BASE_CASES, *regression_cases()]
