import psycopg
import pytest

from upgrader import db, engine, preflight

NEW, OLD = engine.NEW, engine.OLD


def finish(env="north"):
    with db.product(env) as c:
        while engine.run_batch(c, env):
            pass


def table(env, release):
    with db.connect() as c:
        return c.execute(f"SELECT * FROM {engine.score_table(env, release)} ORDER BY patient_id").fetchall()


def served(env="north"):
    with db.connect() as c:
        return {r["release"] for r in c.execute(f"SELECT DISTINCT release FROM {env}_app.patient_score").fetchall()}


def cut_over(env="north"):
    with db.product(env) as c:
        return engine.cut_over(c, env)


def test_a_batch_that_dies_half_way_leaves_nothing_behind():
    before = table("north", NEW)
    with db.product("north") as c:
        at = engine.upgrade_row(c, "north")["batches_done"]
    dead = psycopg.connect(db.url(), row_factory=psycopg.rows.dict_row)
    db.become(dead, "north")

    def die():
        written = dead.execute(f"SELECT count(*) AS n FROM {engine.score_table('north', NEW)}").fetchone()["n"]
        assert written > len(before)
        dead.close()

    with pytest.raises(psycopg.OperationalError):
        engine.run_batch(dead, "north", half_way=die)
    assert table("north", NEW) == before
    with db.product("north") as c:
        assert engine.upgrade_row(c, "north")["batches_done"] == at


def test_resumed_upgrade_ends_with_the_same_rows_as_one_that_never_stopped(conn):
    finish()
    with db.product("north") as c:
        engine.rebuild_changed(c, "north")
    resumed = table("north", NEW)
    conn.execute(f"TRUNCATE {engine.score_table('north', NEW)}")
    conn.execute("UPDATE north_app.upgrade SET batches_done = 0")
    conn.commit()
    finish()
    assert table("north", NEW) == resumed


def test_cut_over_is_refused_while_batches_are_left():
    with pytest.raises(engine.Refused, match="batches"):
        cut_over()
    assert served() == {OLD}


def test_cut_over_is_refused_for_patients_whose_records_moved_after_their_batch():
    finish()
    with pytest.raises(engine.Refused) as refused:
        cut_over()
    finding = refused.value.finding
    assert finding["changed"] > 0 and finding["gone"] > 0
    assert finding["total"] == finding["changed"] + finding["gone"] + finding["missing"]
    assert sum(finding["batches"].values()) == finding["total"]
    assert served() == {OLD}
    with db.product("north") as c:
        assert engine.rebuild_changed(c, "north") == finding["total"]
    cut_over()
    assert served() == {NEW}


def test_only_the_affected_patients_are_rebuilt():
    finish()
    before = {r["patient_id"]: r for r in table("north", NEW)}
    with db.product("north") as c:
        ids = {d["patient_id"] for d in engine.differences(c, "north", NEW)}
        engine.rebuild_changed(c, "north")
    after = {r["patient_id"]: r for r in table("north", NEW)}
    assert {p for p in before.keys() | after.keys() if before.get(p) != after.get(p)} == ids
    assert 0 < len(ids) < len(before) / 5


@pytest.mark.parametrize("change", [
    "UPDATE north_data.record SET value = value + 1 WHERE record_id = (SELECT max(record_id) FROM north_data.record)",
    "DELETE FROM north_data.record WHERE record_id = (SELECT max(record_id) FROM north_data.record)",
    "INSERT INTO north_data.record (patient_id, kind, value, taken_on) VALUES (9, 'lab', 0.9, '2026-01-01')",
    "INSERT INTO north_data.patient SELECT max(patient_id) + 1 FROM north_data.patient",
])
def test_correction_deletion_late_record_and_new_patient_each_stop_the_cut_over(conn, change):
    finish()
    with db.product("north") as c:
        engine.rebuild_changed(c, "north")
    conn.execute(change)
    conn.commit()
    with pytest.raises(engine.Refused) as refused:
        cut_over()
    assert refused.value.finding["total"] == 1


def test_a_load_that_commits_during_the_cut_over_is_not_lost(conn):
    """The load commits after the check and before the switch; its refresh then has to see the new release."""
    finish()
    with db.product("north") as c:
        engine.rebuild_changed(c, "north")

    def load_commits():
        conn.execute("UPDATE north_data.record SET value = 0.99 WHERE patient_id = 5")
        conn.commit()
        with db.product("north") as other:
            other.execute("SET lock_timeout = '200ms'")
            with pytest.raises(psycopg.errors.LockNotAvailable):
                engine.refresh_served(other, "north")

    with db.product("north") as c:
        engine.cut_over(c, "north", before_switch=load_commits)
    with db.product("north") as c:
        engine.refresh_served(c, "north")
        assert engine.differences(c, "north", NEW) == []


def test_roll_back_serves_the_old_release_with_records_that_arrived_since():
    finish()
    with db.product("north") as c:
        engine.rebuild_changed(c, "north")
    cut_over()
    engine.land_load("north")
    with db.product("north") as c:
        assert engine.differences(c, "north", OLD)
        engine.roll_back(c, "north")
    assert served() == {OLD}
    with db.product("north") as c:
        assert engine.differences(c, "north", OLD) == []
    engine.land_load("north")
    with pytest.raises(engine.Refused):
        cut_over()


def test_preflight_names_what_only_the_customer_can_fix(conn):
    found = {c["id"]: c for c in preflight.check(conn, "east")}
    assert {i for i, c in found.items() if not c["ok"]} == {"create", "views"}
    assert "GRANT CREATE ON SCHEMA east_app" in found["create"]["fix"]
    assert "east_reports.outreach_list" in found["views"]["detail"]
    with db.product("east") as c, pytest.raises(engine.Refused, match="customer"):
        engine.prepare(c, "east")
    with pytest.raises(psycopg.errors.InsufficientPrivilege), db.product("east") as c:
        c.execute("CREATE TABLE east_app.probe (x int)")

    rows = conn.execute("SELECT * FROM east_reports.outreach_list ORDER BY patient_id").fetchall()
    preflight.apply_fix(conn, "east", "create")
    preflight.apply_fix(conn, "east", "views")
    assert all(c["ok"] for c in preflight.check(conn, "east"))
    assert conn.execute("SELECT * FROM east_reports.outreach_list ORDER BY patient_id").fetchall() == rows
    conn.commit()
    with db.product("east") as c:
        engine.prepare(c, "east")
    finish("east")
    cut_over("east")
    assert served("east") == {NEW}


def test_the_product_cannot_write_to_the_customers_records():
    with pytest.raises(psycopg.errors.InsufficientPrivilege), db.product("north") as c:
        c.execute("DELETE FROM north_data.record")
