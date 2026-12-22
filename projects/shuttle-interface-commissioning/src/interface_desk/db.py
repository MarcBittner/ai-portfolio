import os
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .pipeline import CHANGES, TESTS

SCHEMA = """
CREATE TABLE IF NOT EXISTS change_request (
    id text PRIMARY KEY,
    applied_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS test_result (
    test_id text PRIMARY KEY,
    passed boolean NOT NULL,
    result jsonb NOT NULL,
    changes_applied text[] NOT NULL
);
"""


@contextmanager
def connect():
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as conn:
        yield conn


def init():
    with connect() as conn:
        conn.execute(SCHEMA)


def reset():
    with connect() as conn:
        conn.execute("TRUNCATE change_request, test_result")


def applied(conn):
    return [r["id"] for r in conn.execute("SELECT id FROM change_request ORDER BY id")]


def settings(conn):
    done = set(applied(conn))
    return {c["setting"]: change_id in done for change_id, c in CHANGES.items()}


def apply_change(conn, change_id):
    conn.execute("INSERT INTO change_request (id) VALUES (%s) ON CONFLICT DO NOTHING", (change_id,))


def save_result(conn, result, changes):
    conn.execute(
        "INSERT INTO test_result (test_id, passed, result, changes_applied) VALUES (%s, %s, %s, %s) "
        "ON CONFLICT (test_id) DO UPDATE SET passed = EXCLUDED.passed, result = EXCLUDED.result, changes_applied = EXCLUDED.changes_applied",
        (result["test_id"], result["passed"], Jsonb(result), changes),
    )


def state(conn):
    changes = applied(conn)
    rows = {r["test_id"]: r for r in conn.execute("SELECT * FROM test_result")}
    tests = []
    for test_id, case in TESTS.items():
        row = rows.get(test_id)
        if row is None:
            status = "not run"
        elif sorted(row["changes_applied"]) != changes:
            status = "re-test"
        else:
            status = "pass" if row["passed"] else "fail"
        tests.append({"id": test_id, "stage": case["stage"], "name": case["name"], "status": status, "result": row["result"] if row else None})
    open_tests = [t["id"] for t in tests if t["status"] != "pass"]
    return {
        "tests": tests,
        "changes": [{"id": k, **{f: v[f] for f in ("title", "link", "before", "after")}, "applied": k in changes} for k, v in CHANGES.items()],
        "go_live": {"ready": not open_tests, "open_tests": open_tests},
    }
