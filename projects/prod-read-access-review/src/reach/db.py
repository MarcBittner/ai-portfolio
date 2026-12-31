"""Asks a real PostgreSQL. Everything runs in one transaction that is rolled back, so nothing a visitor does stays."""
import os
import threading
from pathlib import Path

import psycopg
from psycopg import sql

from . import world

DSN = os.environ.get("DATABASE_URL", "postgres://postgres@127.0.0.1:5432/postgres")
_lock = threading.Lock()


def load():
    with psycopg.connect(DSN, autocommit=True) as c:
        c.execute((Path(__file__).parent / "db.sql").read_text())


def change_sql(tenant, columns):
    """The statements the pull request makes in the database, in the order they run."""
    role = sql.Identifier(world.user_for(tenant))
    out = [sql.SQL("CREATE ROLE {} LOGIN IN ROLE rds_iam").format(role),
           sql.SQL("GRANT USAGE ON SCHEMA clinical TO {}").format(role)]
    for table, cols in columns.items():
        out.append(sql.SQL("GRANT SELECT ({}) ON clinical.{} TO {}").format(
            sql.SQL(", ").join(map(sql.Identifier, cols)), sql.Identifier(table), role))
        out.append(sql.SQL("CREATE POLICY {} ON clinical.{} FOR SELECT TO {} USING (tenant_id = {})").format(
            sql.Identifier("only_" + world.user_for(tenant)), sql.Identifier(table), role, sql.Literal(tenant)))
    return out


def _try(cur, statement, params=()):
    cur.execute("SAVEPOINT p")
    try:
        cur.execute(statement, params)
        rows = cur.fetchall() if cur.description else []
        count = len(rows) if cur.description else cur.rowcount
        answer = (True, count, rows)
    except psycopg.errors.InsufficientPrivilege as e:
        answer = (False, 0, str(e).split("\n")[0])
    cur.execute("ROLLBACK TO SAVEPOINT p")
    return answer


def _probe(cur, tenant, columns, own):
    out = {}
    read, foreign = [], []
    for table, cols in columns.items():
        q = f"SELECT {', '.join(cols)} FROM clinical.{table}"
        ok, n, info = _try(cur, q)
        read.append((q, ok, f"{n} rows" if ok else info, ok and n >= own[table]))
        more = max(0, n - own[table])
        foreign.append((q, ok and more > 0, f"{more} rows of other hospitals" if ok else info, more))
    out["own"], out["tenant"] = read, foreign
    q = "SELECT patient_name FROM clinical.patients"
    ok, n, info = _try(cur, q)
    out["name"] = [(q, ok and n > 0, f"{n} patient names" if ok else info, n)]
    out["table"] = []
    for table, cols in world.TABLES.items():
        if table not in columns:
            q = f"SELECT {cols[0]} FROM clinical.{table}"
            ok, n, info = _try(cur, q)
            out["table"].append((q, ok and n > 0, f"{n} rows" if ok else info, n))
    out["write"] = []
    for q in ("UPDATE clinical.messages SET priority = 'routine'", "DELETE FROM clinical.escalations"):
        ok, n, info = _try(cur, q)
        out["write"].append((q, ok and n > 0, f"{n} rows would change" if ok else info, n))
    return out


def probe(tenant, columns):
    """Answers as each of the two database users: {user: {question: [(sql, reaches, answer, extra)]}}."""
    with _lock, psycopg.connect(DSN) as conn:
        cur = conn.cursor()
        try:
            cur.execute("SELECT pg_advisory_xact_lock(7)")
            own = {}
            for table in world.TABLES:
                cur.execute(sql.SQL("SELECT count(*) FROM clinical.{} WHERE tenant_id = %s").format(sql.Identifier(table)), (tenant,))
                own[table] = cur.fetchone()[0]
            for statement in change_sql(tenant, columns):
                cur.execute(statement)
            out = {}
            for user in (world.user_for(tenant), world.OTHER_USER):
                cur.execute(sql.SQL("SET LOCAL ROLE {}").format(sql.Identifier(user)))
                out[user] = _probe(cur, tenant, columns, own)
                cur.execute("RESET ROLE")
            return out
        finally:
            conn.rollback()
