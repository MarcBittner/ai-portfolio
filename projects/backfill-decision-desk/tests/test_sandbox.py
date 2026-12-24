import pytest

from backfill.plan import Inputs
from backfill.project import load_project, sample_manifest
from backfill.sandbox import SandboxError, drill, rehearse
from tests.test_plan import BASE


def run(manifest=None, **changes):
    r = rehearse(load_project(manifest or sample_manifest()), Inputs(**{**BASE, **changes}))
    return {x["plan"]: x for x in r["results"]}


@pytest.fixture(scope="module")
def tonight():
    return run()


def table(result, name):
    return next(t for t in result["tables"] if t["model"] == name)


def test_the_plan_leaves_every_table_equal_to_a_clean_build(tonight):
    r = tonight["repair"]
    assert (r["wrong"], r["duplicates"], r["history_lost"], r["sent_changed"]) == (0, 0, 0, 0)
    assert r["correction_matches"] is True and r["surprises"] == 0


def test_rerunning_only_the_bad_days_leaves_all_four_kinds_of_damage(tonight):
    r = tonight["bad_days"]
    assert table(r, "clinic_wear_28d")["wrong"] > 0  # 12 to 15 Nov
    assert table(r, "clinic_wear_daily")["duplicates"] > 0  # append ran twice
    assert table(r, "short_wear_calls")["wrong"] > 0  # merge cannot remove a row
    assert r["sent_changed"] > 0
    assert r["history_lost"] == 0


def test_full_refresh_wipes_history_that_landing_no_longer_has(tonight):
    r = tonight["full_refresh"]
    assert table(r, "fct_wear_sessions")["history_lost"] > 5000
    assert r["sent_changed"] > 0


def test_the_numbers_in_the_readme(tonight):
    assert (tonight["bad_days"]["wrong"], tonight["bad_days"]["duplicates"]) == (746, 312)
    assert tonight["full_refresh"]["history_lost"] == 25_407


def test_waiting_leaves_wrong_rows_exactly_where_the_plan_said():
    r = run(start="2026-11-21T20:00")["repair"]
    assert r["wrong"] > 0 and r["surprises"] == 0


@pytest.mark.parametrize("fault", [
    {"column": "session_id"}, {"column": "order_id"}, {"column": "firmware"}, {"column": "gap_minutes"}, {"column": "clinic_id"}, {"column": "*"},
    {"source": "landing.orders", "column": "payer", "date_column": "order_date", "keep_days": None},
])
def test_other_faults_are_repaired_without_surprises(fault):
    r = run(**fault)["repair"]
    assert r["surprises"] == 0, [t for t in r["tables"] if t["wrong"] or t["duplicates"]]


def test_a_payer_fault_gets_a_matching_correction():
    r = run(source="landing.orders", column="payer", date_column="order_date", keep_days=None)["repair"]
    assert r["correction_matches"] is True and r["wrong"] == 0


def test_the_readers_own_sql_changes_the_result():
    m = sample_manifest()
    n = m["nodes"]["model.monitor_platform.clinic_wear_28d"]
    n["compiled_code"] = n["compiled_code"].replace("interval 27 day", "interval 1 day")
    r = run(m)
    assert r["repair"]["wrong"] == 0
    assert table(r["bad_days"], "clinic_wear_28d")["wrong"] < table(run()["bad_days"], "clinic_wear_28d")["wrong"]


def test_a_job_that_dies_half_way_rolls_back_and_resumes():
    project, inputs = load_project(sample_manifest()), Inputs(**BASE)
    stopped = drill(project, inputs, stop_at=2, resume=False)
    f = stopped["failed"]
    assert f["deleted_before_failure"] > 0 and f["rows_before"] == f["rows_after"]
    assert stopped["wrong"] > 0 and any(p["ship"] is False for p in stopped["products"])
    done = drill(project, inputs, stop_at=2, resume=True)
    assert done["wrong"] == done["duplicates"] == 0 and all(p["ship"] for p in done["products"])


@pytest.mark.parametrize("sql", [
    "select * from read_text('/etc/passwd')",
    "select a.session_id, b.upload_date from range(100000000) a(session_id), range(100000000) b(upload_date) order by random()",
])
def test_hostile_sql_is_stopped(sql):
    m = sample_manifest()
    m["nodes"]["model.monitor_platform.short_wear_calls"]["compiled_code"] = sql
    m["nodes"]["model.monitor_platform.fct_wear_sessions"]["compiled_code"] = sql
    with pytest.raises(SandboxError):
        rehearse(load_project(m), Inputs(**BASE), timeout=3)


def test_a_project_on_other_tables_gets_a_plan_but_no_rehearsal():
    m = sample_manifest()
    m["sources"]["source.monitor_platform.landing.wear_sessions"]["identifier"] = "visits"
    m["sources"]["source.monitor_platform.landing.wear_sessions"]["name"] = "visits"
    with pytest.raises(SandboxError, match="sample landing tables"):
        rehearse(load_project(m), Inputs(**{**BASE, "source": "landing.visits"}))


def test_a_source_without_dates_is_refused_in_words():
    with pytest.raises(SandboxError, match="has no dates"):
        run(source="landing.clinics", column="region", date_column="", keep_days=None)


def test_a_product_with_days_that_stay_wrong_may_not_go_out_after_the_resume():
    done = drill(load_project(sample_manifest()), Inputs(**{**BASE, "keep_days": 9}), stop_at=2, resume=True)
    ships = {p["label"]: p["ship"] for p in done["products"]}
    assert ships["AI assistant for clinic managers"] is False and ships["Firmware rollout watch"] is True
