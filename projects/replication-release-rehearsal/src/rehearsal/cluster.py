"""The PostgreSQL server: two template databases, and a private pair of copies for each rehearsal."""

import hashlib
import inspect
import os
import secrets
import time
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg import sql

from . import sample

RUNNER = "release_runner"

# The same device DMS uses on a PostgreSQL source: DDL is not in the change log, so a trigger writes it to a table that is.
CAPTURE = """
CREATE TABLE awsdms_ddl_audit (id bigserial PRIMARY KEY, tag text, relid bigint, relname text, cols jsonb, pk jsonb);
CREATE FUNCTION awsdms_intercept_ddl() RETURNS event_trigger LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public AS $$
DECLARE r record;
BEGIN
  IF tg_event = 'sql_drop' THEN
    INSERT INTO awsdms_ddl_audit (tag, relid, relname)
      SELECT tg_tag, objid, object_name FROM pg_event_trigger_dropped_objects()
       WHERE object_type = 'table' AND schema_name = 'public';
  ELSE
    INSERT INTO awsdms_ddl_audit (tag, relid, relname, cols, pk)
      SELECT tg_tag, c.oid, c.relname, table_columns(c.oid), table_key(c.oid) FROM pg_class c
       WHERE c.relkind = 'r' AND c.relnamespace = 'public'::regnamespace AND c.oid IN
         (SELECT objid FROM pg_event_trigger_ddl_commands() WHERE classid = 'pg_class'::regclass);
  END IF;
END $$;
CREATE EVENT TRIGGER awsdms_intercept_ddl ON ddl_command_end EXECUTE FUNCTION awsdms_intercept_ddl();
CREATE EVENT TRIGGER awsdms_intercept_drop ON sql_drop EXECUTE FUNCTION awsdms_intercept_ddl();
"""
CATALOG = """
CREATE FUNCTION table_columns(t oid) RETURNS jsonb LANGUAGE sql STABLE AS $$
  SELECT coalesce(jsonb_agg(jsonb_build_object('n', a.attnum, 'name', a.attname, 'required', a.attnotnull,
           'type', format_type(a.atttypid, a.atttypmod), 'default', pg_get_expr(d.adbin, d.adrelid),
           'made', a.attidentity <> '' OR a.attgenerated <> '',
           'refs', (SELECT jsonb_build_array(f.relname, k.attname) FROM pg_constraint c JOIN pg_class f ON f.oid = c.confrelid
             JOIN pg_attribute k ON k.attrelid = c.confrelid AND k.attnum = c.confkey[1]
             WHERE c.conrelid = t AND c.contype = 'f' AND c.conkey = ARRAY[a.attnum] LIMIT 1)) ORDER BY a.attnum), '[]')
    FROM pg_attribute a LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
   WHERE a.attrelid = t AND a.attnum > 0 AND NOT a.attisdropped $$;
CREATE FUNCTION table_key(t oid) RETURNS jsonb LANGUAGE sql STABLE AS $$
  SELECT coalesce(jsonb_agg(a.attname ORDER BY array_position(i.indkey::int2[], a.attnum)), '[]')
    FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY (i.indkey)
   WHERE i.indrelid = t AND i.indisprimary $$;
"""
VERSION = hashlib.sha256((inspect.getsource(sample) + CAPTURE + CATALOG).encode()).hexdigest()[:10]
SOURCE, TARGET = f"rr_source_{VERSION}", f"rr_reporting_{VERSION}"
_password = secrets.token_hex(16)


def dsn() -> str:
    return os.environ.get("DATABASE_URL", "postgresql://app@/postgres?host=/tmp")


def connect(db: str | None = None, runner: bool = False) -> psycopg.Connection:
    extra: dict = {"dbname": db} if db else {}
    if runner:
        extra |= {"user": RUNNER, "password": _password, "options": "-c statement_timeout=4s -c lock_timeout=2s"}
    return psycopg.connect(dsn(), autocommit=True, connect_timeout=5, **extra)


def prepare() -> None:
    """Make the role and the two templates once per version of the sample, and clear what a stopped run left."""
    with connect() as c:
        c.execute("SELECT pg_advisory_lock(260118)")
        if not c.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [RUNNER]).fetchone():
            c.execute(f"CREATE ROLE {RUNNER} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE CONNECTION LIMIT 12")
        c.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(sql.Identifier(RUNNER), sql.Literal(_password)))
        for (slot,) in c.execute(
            "SELECT slot_name FROM pg_replication_slots WHERE slot_name LIKE 'rr\\_run\\_%' AND NOT active"
        ).fetchall():
            c.execute("SELECT pg_drop_replication_slot(%s)", [slot])
        have = {d for (d,) in c.execute("SELECT datname FROM pg_database WHERE datname LIKE 'rr\\_%'")}
        for d in have:
            if d.startswith("rr_run_"):
                drop(c, d)
        if TARGET not in have:
            drop(c, SOURCE)
            for name, more in ((SOURCE, sample.SCHEMA), (TARGET + "_new", sample.SCHEMA)):
                drop(c, name)
                c.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(sql.Identifier(name)))
                with connect(name) as d:
                    d.execute(f"GRANT CREATE ON SCHEMA public TO {RUNNER}")
                    d.execute(CATALOG)
                    d.execute(f"SET ROLE {RUNNER}")
                    d.execute(more)
                    for table, data in sample.rows().items():
                        with d.cursor().copy(f"COPY {table} FROM STDIN") as copy:
                            for row in data:
                                copy.write_row(row)
                    if name != SOURCE:
                        # The full load copies tables and keys. Checks and references stay on the source.
                        for t, k in d.execute(
                            "SELECT conrelid::regclass::text, conname FROM pg_constraint"
                            " WHERE contype IN ('f', 'c') AND connamespace = 'public'::regnamespace"
                        ):
                            d.execute(f"ALTER TABLE {t} DROP CONSTRAINT {k}")
                        for view, (_, query) in sample.REPORTS.items():
                            d.execute(f"CREATE VIEW {view} AS {query}")
                    d.execute("RESET ROLE")
                    if name == SOURCE:
                        d.execute(CAPTURE)
            c.execute(sql.SQL("ALTER DATABASE {} RENAME TO {}").format(sql.Identifier(TARGET + "_new"), sql.Identifier(TARGET)))


def drop(c: psycopg.Connection, name: str) -> None:
    c.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))


@contextmanager
def pair() -> Iterator[tuple[str, str, str]]:
    """A source and a reporting database of one's own, and a slot that keeps the changes of the source."""
    key = "rr_run_" + secrets.token_hex(6)
    names = (key + "_s", key + "_r")
    with connect() as c:
        try:
            for name, template in zip(names, (SOURCE, TARGET), strict=True):
                for attempt in range(5):
                    try:
                        c.execute(
                            sql.SQL("CREATE DATABASE {} TEMPLATE {} STRATEGY file_copy").format(
                                sql.Identifier(name), sql.Identifier(template)
                            )
                        )
                        break
                    except psycopg.errors.ObjectInUse:
                        if attempt == 4:
                            raise
                        time.sleep(0.2)
            with connect(names[0]) as s:
                s.execute("SELECT pg_create_logical_replication_slot(%s, 'test_decoding')", [key])
            yield names[0], names[1], key
        finally:
            c.execute("SELECT pg_drop_replication_slot(slot_name) FROM pg_replication_slots WHERE slot_name = %s", [key])
            for name in names:
                drop(c, name)
