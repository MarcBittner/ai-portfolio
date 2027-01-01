"""Creating the schema as an administrator, and running every query inside one district."""

import hmac
import os
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

SCHEMAS = ("guarded", "bare")


def bootstrap(admin_url):
    """Fresh schema; returns the connection string of the application role."""
    # From this boot's secret, so that preparing the schema again does not lock out who is signed in.
    password = hmac.new(os.environ["FAIRTURN_SECRET"].encode(), b"app-role", "sha256").hexdigest()
    with psycopg.connect(admin_url, autocommit=True) as admin:
        for role, login in (("fairturn_owner", "NOLOGIN"), ("fairturn_app", "LOGIN")):
            if not admin.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", [role]).fetchone():
                admin.execute(f"CREATE ROLE {role} {login}")
        admin.execute(
            sql.SQL("ALTER ROLE fairturn_app LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE PASSWORD {}")
            .format(sql.Literal(password))
        )
        admin.execute("ALTER ROLE fairturn_app SET search_path = guarded")
        for schema in SCHEMAS:
            admin.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
            admin.execute(f"CREATE SCHEMA {schema} AUTHORIZATION fairturn_owner")
        with admin.transaction():
            admin.execute("SET LOCAL ROLE fairturn_owner")
            admin.execute(Path(__file__).with_name("schema.sql").read_text())
    return make_conninfo(admin_url, user="fairturn_app", password=password)


@contextmanager
def district_tx(district, schema="guarded"):
    """One transaction that may see one district. The setting ends with the transaction."""
    from django.db import connection, transaction

    if schema not in SCHEMAS:
        raise ValueError("unknown schema")
    with transaction.atomic():
        with connection.cursor() as cursor:
            if schema != "guarded":
                cursor.execute(f"SET LOCAL search_path = {schema}")
            if district is not None:
                cursor.execute("SELECT set_config('app.district', %s, true)", [str(district)])
        yield
