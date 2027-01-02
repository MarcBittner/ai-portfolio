"""PostgreSQL. The app reads as coach_app, one client per transaction, and keeps nothing it writes."""

import os
import secrets
from contextlib import contextmanager
from functools import cache
from pathlib import Path

import psycopg
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from callprep import corpus, sync

SQL = Path(__file__).parent / "sql"
PASSWORD = secrets.token_urlsafe(24)
_pool = None


@cache
def sql(name):
    return (SQL / f"{name}.sql").read_text()


def admin_url():
    return os.environ["DATABASE_URL"]


def app_url():
    return make_conninfo(admin_url(), user="coach_app", password=PASSWORD)


def set_client(cur, client_id):
    cur.execute(sql("set_client"), [client_id])


def reset():
    """Build the tables afresh and load the made-up calls and the first batch of rows."""
    close()
    with psycopg.connect(admin_url()) as conn, conn.cursor() as cur:
        cur.execute(sql("schema"))
        cur.execute(psycopg.sql.SQL("ALTER ROLE coach_app PASSWORD {}").format(psycopg.sql.Literal(PASSWORD)))
        for client_id, client in corpus.CLIENTS.items():
            if client_id == "coaches":
                continue
            set_client(cur, client_id)
            for call in corpus.client_calls(client_id):
                cur.execute("INSERT INTO call VALUES (%s, %s, %s)", [client_id, call["call_id"], call["date"]])
                for turn in call["turns"]:
                    cur.execute(
                        "INSERT INTO turn VALUES (%s, %s, %s, %s, %s, %s, %s)",
                        [client_id, call["call_id"], turn["turn_no"], turn["start_ms"], turn["speaker"],
                         turn["role"], turn["text"]],
                    )
            cur.execute("INSERT INTO sync_state VALUES (%s, NULL)", [client_id])
            for name in client["batches"]:
                sync.load_batch(cur, client_id, sync.read_batch(name))


def close():
    global _pool
    if _pool:
        _pool.close()
        _pool = None


def pool(size=4):
    global _pool
    if not _pool:
        _pool = ConnectionPool(
            app_url(), min_size=1, max_size=size, open=True, timeout=10,
            kwargs={"autocommit": True, "row_factory": dict_row},
        )
    return _pool


@contextmanager
def for_client(client_id):
    """A cursor that sees one client. Everything it changes is rolled back, so visitors stay apart."""
    with pool().connection() as conn, conn.transaction(force_rollback=True), conn.cursor() as cur:
        set_client(cur, client_id)
        yield cur
