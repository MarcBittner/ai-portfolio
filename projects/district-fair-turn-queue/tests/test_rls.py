"""No district reads another's pupils: the database itself holds the rule."""

import psycopg
import pytest
from conftest import ADMIN_URL


def test_every_table_with_a_district_forces_row_security(app_url):
    with psycopg.connect(ADMIN_URL) as admin:
        rows = admin.execute(
            """SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity
                 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                 JOIN pg_attribute a ON a.attrelid = c.oid AND a.attname = 'district_id'
                WHERE n.nspname = 'guarded' AND c.relkind = 'r'"""
        ).fetchall()
    assert {name for name, _, _ in rows} == {"pupil", "application", "confirmation"}
    assert all(enabled and forced for _, enabled, forced in rows)


def test_application_role_owns_nothing_and_cannot_bypass(app_url):
    with psycopg.connect(app_url) as app:
        superuser, bypass = app.execute(
            "SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user"
        ).fetchone()
        owned = app.execute("SELECT count(*) FROM pg_tables WHERE tableowner = current_user").fetchone()[0]
    assert (superuser, bypass, owned) == (False, False, 0)


def seed(app, district, number):
    with app.transaction():
        app.execute("SELECT set_config('app.district', %s, true)", [str(district)])
        app.execute(
            "INSERT INTO pupil (run_id, district_id, pupil_number, full_name, grade) VALUES (0, %s, %s, 'Test', 1)",
            [district, number],
        )


def test_no_district_set_reads_nothing_and_fails_loudly(app_url):
    with psycopg.connect(app_url) as app:
        seed(app, 1, 900001)
        with pytest.raises(psycopg.Error, match="no district set"):
            app.execute("SELECT * FROM pupil WHERE run_id = 0").fetchall()


def test_a_used_connection_does_not_carry_the_last_district(app_url):
    with psycopg.connect(app_url, autocommit=True) as app:
        seed(app, 2, 900002)
        with app.transaction():
            app.execute("SELECT set_config('app.district', '2', true)")
            assert app.execute("SELECT count(*) FROM pupil WHERE run_id = 0 AND district_id = 2").fetchone()[0]
        with pytest.raises(psycopg.Error, match="no district set"):
            app.execute("SELECT * FROM pupil WHERE run_id = 0")


def test_write_for_another_district_is_refused(app_url):
    with psycopg.connect(app_url) as app, pytest.raises(psycopg.errors.InsufficientPrivilege), app.transaction():
        app.execute("SELECT set_config('app.district', '1', true)")
        app.execute(
            "INSERT INTO pupil (run_id, district_id, pupil_number, full_name, grade) VALUES (0, 2, 5, 'x', 1)"
        )


def test_the_same_pupil_number_in_two_districts_tells_nothing(app_url):
    with psycopg.connect(app_url) as app:
        seed(app, 3, 900003)
        seed(app, 4, 900003)
