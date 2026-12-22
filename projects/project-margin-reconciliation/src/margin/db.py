import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

HERE = Path(__file__).parent
PRACTICES = ["All", "Architecture", "Geospatial", "Infrastructure"]


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def reset() -> None:
    with connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(1)")
        conn.execute((HERE / "schema.sql").read_text())
        conn.execute((HERE / "seed.sql").read_text())


def ready() -> bool:
    with connect() as conn:
        return conn.execute("SELECT to_regclass('model.refresh_log') AS t").fetchone()["t"] is not None


def as_reader(conn: psycopg.Connection, practice: str) -> None:
    conn.execute("SELECT set_config('app.practice', %s, true)", (practice,))
    conn.execute("SET LOCAL ROLE report_reader")


def projects(practice: str) -> list[dict]:
    with connect() as conn:
        as_reader(conn, practice)
        return conn.execute("SELECT * FROM model.project_measures ORDER BY project_code").fetchall()


def months(practice: str, code: str) -> list[dict]:
    with connect() as conn:
        as_reader(conn, practice)
        return conn.execute(
            """SELECT d.month_label, f.category, f.amount, f.hours
                 FROM model.fact_project_finance f
                 JOIN model.dim_project p USING (project_key)
                 JOIN model.dim_date d USING (month_key)
                WHERE p.project_code = %s ORDER BY d.month_key, f.category""",
            (code,),
        ).fetchall()


def close_status() -> dict:
    with connect() as conn:
        return {
            "reconciliation": conn.execute(
                """SELECT to_char(month_key, 'Mon YYYY') AS month, category, report_amount, ledger_amount, difference
                     FROM model.reconciliation ORDER BY month_key, category"""
            ).fetchall(),
            "exceptions": conn.execute("SELECT * FROM src.exceptions ORDER BY kind").fetchall(),
            "refresh": conn.execute("SELECT * FROM model.refresh_log ORDER BY id DESC LIMIT 1").fetchone(),
        }


def refresh() -> None:
    with connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(1)")
        conn.execute("CALL model.refresh_model()")


def fix(kind: str, ref: str, target: str | None) -> bool:
    with connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(1)")
        found = conn.execute("SELECT 1 FROM src.exceptions WHERE kind = %s AND ref = %s", (kind, ref)).fetchone()
        if not found:
            return False
        if kind == "duplicate_batch":
            conn.execute("INSERT INTO src.excluded_batch VALUES (%s)", (ref,))
        elif kind == "manual_accrual":
            conn.execute("INSERT INTO src.included_accrual VALUES (%s)", (int(ref),))
        else:
            if not conn.execute("SELECT 1 FROM src.project WHERE project_code = %s", (target,)).fetchone():
                return False
            conn.execute("INSERT INTO src.code_alias VALUES (%s, %s)", (ref, target))
    return True
