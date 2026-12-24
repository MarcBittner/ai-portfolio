from itertools import permutations

import duckdb
import pytest
from hand_case import A, make_store, stay

from readmit_tieout.engine import Definition, Refused, reconcile, release
from readmit_tieout.fixes import apply_fixes
from readmit_tieout.runner import repair
from readmit_tieout.store import SAMPLE_SQL

OCT = Definition(month="2026-10")
SQL_CAUSES = ["fanout", "timezone", "dropped", "planned"]


@pytest.fixture(scope="module")
def store():
    return make_store()


def effects(result):
    return {c["id"]: (c["den"], c["num"]) for c in result["causes"]}


def csns(result, cause):
    return sorted(r["csn"] for c in result["causes"] if c["id"] == cause for r in c["rows"])


def test_hand_case_every_row_lands_in_the_right_cause(store):
    r = reconcile(store, SAMPLE_SQL, OCT)
    assert (r["report"]["num"], r["report"]["den"]) == (3, 8)
    assert (r["clarity"]["num"], r["clarity"]["den"]) == (1, 7)
    assert effects(r) == {
        "fanout": (-1, -1),
        "timezone": (0, 0),
        "dropped": (1, 0),
        "planned": (0, -1),
        "late": (1, 0),
        "stale": (-1, 0),
        "deleted": (-1, 0),
    }
    assert csns(r, "timezone") == [3, 4]
    assert csns(r, "stale") == [9]
    assert csns(r, "deleted") == [10]
    assert r["causes"][-1]["after"] == r["clarity"]
    assert r["verdict"]["status"] == "blocked"


def test_equal_totals_with_wrong_rows_stay_blocked(store):
    # With duplicates and planned returns fixed, 1 of 7 meets 1 of 7, made of different patients.
    sql = apply_fixes(SAMPLE_SQL, ["fanout", "planned"], OCT)[0]
    r = reconcile(store, sql, OCT)
    assert r["report"] == r["clarity"]
    assert r["verdict"]["status"] == "blocked"
    assert r["verdict"]["totals_tie"] is True
    assert r["verdict"]["wrong"] == 6
    with pytest.raises(Refused):
        release(store, sql, OCT, [])


@pytest.mark.parametrize("order", list(permutations(SQL_CAUSES)))
def test_fixes_work_in_any_order_and_recover(store, order):
    sql = SAMPLE_SQL
    for cause in order:
        sql = apply_fixes(sql, [cause], OCT)[0]
    r = reconcile(store, sql, OCT)
    assert set(effects(r)) == {"late", "stale", "deleted"}
    assert reconcile(store, sql, OCT, ["replay", "purge"])["verdict"]["status"] == "ready"


def test_replaying_the_load_never_removes_a_deleted_stay(store):
    sql = apply_fixes(SAMPLE_SQL, SQL_CAUSES, OCT)[0]
    assert effects(reconcile(store, sql, OCT, ["replay"])) == {"deleted": (-1, 0)}
    assert set(effects(reconcile(store, sql, OCT, ["purge"]))) == {"late", "stale"}


def test_load_faults_are_traced_to_the_failed_run(store):
    late = next(c for c in reconcile(store, SAMPLE_SQL, OCT)["causes"] if c["id"] == "late")
    assert "22 Oct 2026 01:00" in late["rows"][0]["why"]
    assert "FAILED" in late["rows"][0]["why"]


def test_select_distinct_does_not_cure_the_fan_out(store):
    distinct = SAMPLE_SQL.replace("SELECT\n  n.PAT_ENC_CSN_ID", "SELECT DISTINCT\n  n.PAT_ENC_CSN_ID")
    assert distinct != SAMPLE_SQL
    assert effects(reconcile(store, distinct, OCT))["fanout"] == (-1, -1)


def fixed(**swap):
    sql = apply_fixes(SAMPLE_SQL, SQL_CAUSES, OCT)[0]
    for old, new in swap.values():
        assert old in sql
        sql = sql.replace(old, new)
    return sql


ALL_LOADED = ["replay", "purge"]


def test_reader_mistake_between_loses_the_last_day():
    store = make_store([stay(20, "P20", A, "2026-10-29 09:00", "2026-10-31 11:00")])
    sql = fixed(a=("n.HOSP_DISCH_TIME < $PERIOD_END", "n.HOSP_DISCH_TIME <= '2026-10-31'"))
    r = reconcile(store, sql, OCT, ALL_LOADED)
    assert csns(r, "last_day") == [4, 20]
    assert set(effects(r)) == {"last_day"}


def test_reader_mistake_filtering_the_month_before_lead_hides_returns():
    store = make_store(
        [
            stay(21, "P21", A, "2026-10-20 09:00", "2026-10-25 11:00"),
            stay(22, "P21", A, "2026-11-10 09:00", "2026-11-12 11:00"),
        ]
    )
    sql = fixed(a=("h.ADMIT_CONF_STAT_C = 1", "h.ADMIT_CONF_STAT_C = 1 AND h.HOSP_DISCH_TIME < '2026-11-02'"))
    r = reconcile(store, sql, OCT, ALL_LOADED)
    assert effects(r) == {"month_end_returns": (0, 1)}


def test_reader_mistakes_in_the_population_filters():
    store = make_store(
        [
            stay(30, "P30", A, "2026-10-02 09:00", "2026-10-04 11:00", ADT_PAT_CLASS_C=104),
            stay(31, "P31", A, "2026-10-02 09:00", "2026-10-04 11:00", ADMIT_CONF_STAT_C=3),
            stay(32, "P32", A, "2026-10-02 09:00", "2026-10-04 11:00"),
            stay(33, "P33", A, "2026-10-02 09:00", "2026-10-04 11:00", DISCH_DISP_C=20),
        ],
        test_patients=("P32",),
    )
    assert reconcile(store, fixed(), OCT, ALL_LOADED)["verdict"]["status"] == "ready"
    for old, new, cause, csn in [
        ("h.ADT_PAT_CLASS_C = 101", "1 = 1", "wrong_class", 30),
        ("h.ADMIT_CONF_STAT_C = 1", "1 = 1", "cancelled", 31),
        ("p.IS_TEST_PAT_YN = 'N'", "1 = 1", "test_patient", 32),
        ("n.DISCH_DISP_C NOT IN (2, 7, 20)", "1 = 1", "disposition", 33),
    ]:
        r = reconcile(store, fixed(a=(old, new)), OCT, ALL_LOADED)
        assert csn in csns(r, cause), cause


def test_changing_the_agreed_definition_reopens_the_tie_out(store):
    seven = Definition(month="2026-10", window_days=7)
    r = reconcile(store, fixed(), seven, ALL_LOADED)
    assert effects(r) == {"window": (0, -1)}
    sql = apply_fixes(fixed(), ["window"], seven)[0]
    assert reconcile(store, sql, seven, ALL_LOADED)["verdict"]["status"] == "ready"

    planned = Definition(month="2026-10", planned_count=True)
    r = reconcile(store, fixed(), planned, ALL_LOADED)
    assert effects(r) == {"planned_missing": (0, 1)}
    sql = apply_fixes(fixed(), ["planned_missing"], planned)[0]
    assert reconcile(store, sql, planned, ALL_LOADED)["verdict"]["status"] == "ready"


def test_a_month_whose_return_window_is_open_cannot_be_released(store):
    nov = Definition(month="2026-11")
    r = reconcile(store, fixed(), nov, ALL_LOADED)
    assert not r["causes"]
    assert r["verdict"]["status"] == "too_early"
    with pytest.raises(Refused, match="30 Dec 2026"):
        release(store, fixed(), nov, ALL_LOADED)
    # Seven days after 30 November has already passed on 9 December.
    assert reconcile(store, fixed(), Definition(month="2026-11", window_days=7), ALL_LOADED)["verdict"]["status"] == (
        "ready"
    )


def test_an_unknown_difference_is_named_as_unexplained(store):
    sql = fixed(a=("n.DISCH_DISP_C NOT IN (2, 7, 20)", "n.PAT_ENC_CSN_ID <> 2"))
    r = reconcile(store, sql, OCT, ALL_LOADED)
    assert effects(r) == {"unexplained": (1, 0)}
    assert r["verdict"]["status"] == "blocked"


def test_wrong_unit_blocks_even_when_the_rate_is_right(store):
    sql = fixed(a=("d.DEPARTMENT_NAME,", "'UNIT A' AS DEPARTMENT_NAME,"))
    r = reconcile(store, sql, OCT, ALL_LOADED)
    assert r["report"] == r["clarity"]
    assert csns(r, "unexplained") == [4, 5, 6, 7]


def test_fix_refuses_when_the_text_is_not_there():
    sql, done, missing = apply_fixes("SELECT 1", ["fanout"], OCT)
    assert (sql, done, missing) == ("SELECT 1", [], ["fanout"])


@pytest.mark.parametrize(
    "sql, says",
    [
        ("", "empty"),
        ("SELECT 1; SELECT 2", "one SELECT"),
        ("DROP TABLE PAT_ENC_HSP", "one SELECT"),
        ("SELEC nope", "SELEC"),
        ("SELECT 1 AS X", "PAT_ENC_CSN_ID"),
        ("SELECT * FROM read_csv('/etc/passwd')", "disabled"),
        ("SELECT 1 AS PAT_ENC_CSN_ID, 'A' AS DEPARTMENT_NAME, 7 AS READMIT_FLAG", "0 or 1"),
        ("SELECT NULL AS PAT_ENC_CSN_ID, 'A' AS DEPARTMENT_NAME, 1 AS READMIT_FLAG", "no PAT_ENC_CSN_ID"),
        ("SELECT 'inf'::DOUBLE AS PAT_ENC_CSN_ID, 'A' AS DEPARTMENT_NAME, 1 AS READMIT_FLAG", "whole number"),
        ("SELECT 1.5 AS PAT_ENC_CSN_ID, 'A' AS DEPARTMENT_NAME, 1 AS READMIT_FLAG", "whole number"),
        ("SELECT $WRONG AS PAT_ENC_CSN_ID", "WRONG"),
        ("SELECT i AS PAT_ENC_CSN_ID, 'A' AS DEPARTMENT_NAME, 0 AS READMIT_FLAG FROM range(90000) t(i)", "20,000"),
    ],
)
def test_bad_sql_is_refused_with_a_reason(store, sql, says):
    with pytest.raises(Refused, match=says):
        reconcile(store, sql, OCT)


def test_a_runaway_query_is_stopped(store):
    sql = "SELECT count(*) AS PAT_ENC_CSN_ID FROM range(1000000) a, range(1000000) b WHERE a.range * b.range % 7 = 3"
    with pytest.raises(Refused, match="seconds"):
        reconcile(store, sql, OCT)
    assert reconcile(store, SAMPLE_SQL, OCT)["report"]["den"] == 8


def test_empty_report_is_compared_not_crashed(store):
    r = reconcile(store, fixed(a=("n.HOSP_DISCH_TIME < $PERIOD_END", "1 = 0")), OCT)
    assert r["report"] == {"num": 0, "den": 0, "rate": None}
    assert r["causes"][-1]["after"] == r["clarity"]


def test_a_planned_return_is_shown_with_the_return_encounter(store):
    planned = next(c for c in reconcile(store, SAMPLE_SQL, OCT)["causes"] if c["id"] == "planned")
    assert (planned["rows"][0]["csn"], planned["rows"][0]["compared"]) == (5, 6)


def test_sql_errors_name_the_readers_own_line(store):
    with pytest.raises(Refused, match="LINE 2"):
        reconcile(store, "SELECT 1 AS PAT_ENC_CSN_ID,\n  nope", OCT)
    with pytest.raises(Refused, match="LINE 1: SELECT nope"):
        reconcile(store, "SELECT nope", OCT)


def test_a_nearly_empty_report_is_not_blamed_on_the_last_day():
    store = make_store([stay(20, "P20", A, "2026-10-29 09:00", "2026-10-31 11:00")])
    r = reconcile(store, "SELECT 2 AS PAT_ENC_CSN_ID, 'UNIT A' AS DEPARTMENT_NAME, 0 AS READMIT_FLAG", OCT, ALL_LOADED)
    assert set(effects(r)) == {"unexplained"}


def test_the_released_view_runs_and_returns_the_released_rows():
    store = make_store()
    out = release(store, fixed(), OCT, ALL_LOADED)["files"]
    cur = duckdb.connect(store.warehouse_path, read_only=True)
    repair(cur, store.repair_steps(frozenset(ALL_LOADED)))
    # The repaired tables are temporary here, so the view must be too.
    cur.execute(out[0]["text"].replace("CREATE OR REPLACE VIEW", "CREATE OR REPLACE TEMP VIEW"))
    rows = cur.execute("SELECT PAT_ENC_CSN_ID, READMIT_FLAG FROM RPT_READMIT_30D_2026_10").fetchall()
    assert sorted(rows) == [(1, 1), (2, 0), (4, 0), (5, 0), (6, 0), (7, 0), (8, 0)]
    assert len(out[1]["text"].splitlines()) == 8


@pytest.mark.parametrize(
    "value",
    ["repeat('x', 100000)", "repeat('x', 300000000)", "range(30000000)", "lpad('x', 1500000000, 'y')"],
)
def test_a_query_that_eats_memory_is_stopped_and_the_next_one_runs(store, value):
    sql = (
        f"SELECT i AS PAT_ENC_CSN_ID, 'A' AS DEPARTMENT_NAME, 0 AS READMIT_FLAG, {value} AS BIG FROM range(20000) t(i)"
    )
    with pytest.raises(Refused, match="memory|too much data|seconds"):
        reconcile(store, sql, OCT)
    assert reconcile(store, SAMPLE_SQL, OCT)["report"]["den"] == 8


def test_a_left_out_unit_is_not_blamed_on_utc_when_the_report_uses_hospital_time():
    store = make_store([stay(40, "P40", A, "2026-10-29 09:00", "2026-10-31 20:00")])
    sql = fixed(a=("n.DISCH_DISP_C NOT IN (2, 7, 20)", "n.DEPARTMENT_ID <> 20"))
    r = reconcile(store, sql, OCT, ALL_LOADED)
    assert csns(r, "unexplained") == [4, 5, 6, 7]
    assert set(effects(r)) == {"unexplained"}


def test_units_are_called_off_only_when_a_unit_figure_is_off():
    # One stay left out and another repeated in the same unit: total, rate and unit agree.
    store = make_store()
    sql = f"""WITH ok AS (SELECT * FROM (\n{fixed().replace("NOT IN (2, 7, 20)", "NOT IN (2, 7, 20) AND n.PAT_ENC_CSN_ID <> 8")}\n))
SELECT * FROM ok UNION ALL SELECT * FROM ok WHERE PAT_ENC_CSN_ID = 2"""
    verdict = reconcile(store, sql, OCT, ALL_LOADED)["verdict"]
    assert verdict["totals_tie"] and verdict["wrong"] == 2
    assert "unit" not in verdict["text"]
