"""Two connections: the owner builds the tables once; the app works as a role that does not own them."""

import json
import os
import secrets
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

APP_ROLE = "citygate_app"
# Visitors share one small database; only the most recent keep their copy.
KEEP_VISITORS = 60


def owner_url() -> str:
    return os.environ.get("DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:5432/app")


def set_up(cities: dict) -> str:
    """Create tables and the app role. Returns the connection string the app uses."""
    password = secrets.token_hex(16)
    role = sql.Identifier(APP_ROLE)
    with psycopg.connect(owner_url()) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(7311)")
        conn.execute(Path(__file__).with_name("schema.sql").read_text())
        if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (APP_ROLE,)).fetchone():
            conn.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOBYPASSRLS").format(role))
        conn.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(role, sql.Literal(password)))
        conn.execute(sql.SQL("GRANT SELECT, INSERT, DELETE ON chunks TO {}").format(role))
        conn.execute(sql.SQL("GRANT USAGE ON SEQUENCE chunks_id_seq TO {}").format(role))
        conn.execute(sql.SQL("GRANT SELECT ON district_map TO {}").format(role))
        conn.execute(sql.SQL("GRANT SELECT, INSERT, UPDATE ON visits TO {}").format(role))
        for city in cities.values():
            for district, corners in (city.map or {}).get("districts", {}).items():
                shape = "(" + ",".join(f"({x},{y})" for x, y in corners) + ")"
                conn.execute("INSERT INTO district_map VALUES (%s, %s, %s::polygon)", (city.key, district, shape))
    return make_conninfo(owner_url(), user=APP_ROLE, password=password)


def pool(url: str, size: int = 4) -> ConnectionPool:
    return ConnectionPool(url, min_size=1, max_size=size, kwargs={"row_factory": dict_row}, open=True)


def scope(conn, space: str, city: str) -> None:
    """Name the visitor and the city for the rest of this transaction only."""
    conn.execute("SELECT set_config('app.space', %s, true), set_config('app.city', %s, true)", (space, city))


def district_of(conn, point: list[int]) -> str | None:
    """Point in polygon, on the map of the city this transaction is scoped to."""
    row = conn.execute(
        "SELECT district FROM district_map WHERE area @> point(%s, %s) ORDER BY district LIMIT 1", point
    ).fetchone()
    return row["district"] if row else None


def forget_old_visitors() -> None:
    with psycopg.connect(owner_url()) as conn:
        old = conn.execute("SELECT space FROM visits ORDER BY touched DESC OFFSET %s", (KEEP_VISITORS,)).fetchall()
        for (space,) in old:
            conn.execute("DELETE FROM chunks WHERE space = %s", (space,))
            conn.execute("DELETE FROM visits WHERE space = %s", (space,))


def dumps(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False)
