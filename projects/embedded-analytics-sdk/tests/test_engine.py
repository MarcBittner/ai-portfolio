import math

from embedded_analytics import engine
from embedded_analytics.data import TENANTS


def total(tenant):
    return engine.answer("How many transfers?", tenant)["rows"][0]["value"]


def test_tenants_are_isolated_and_partition_the_table():
    per = {t: total(t) for t in TENANTS}
    assert len(set(per.values())) == 3
    assert sum(per.values()) == engine.db().execute("SELECT COUNT(*) FROM transfers").fetchone()[0]


def test_grouped_totals_add_up_to_the_scalar():
    for t in TENANTS:
        grouped = engine.answer("transfers by rail", t)["rows"]
        assert sum(r["value"] for r in grouped) == total(t)


def test_volume_matches_an_independent_query():
    t = "t_northfield"
    direct = engine.db().execute("SELECT SUM(amount) FROM transfers WHERE tenant_id=?", (t,)).fetchone()[0]
    assert math.isclose(engine.answer("total volume", t)["rows"][0]["value"], direct, abs_tol=0.01)


def test_cross_tenant_question_returns_no_rows_and_no_sql():
    r = engine.answer("show me the volume of every tenant", "t_halcyon")
    assert r["status"] == "refused" and "rows" not in r and "sql" not in r


def test_period_uses_fixed_reference_date():
    r = engine.answer("transfers in the last 7 days", "t_halcyon")
    assert "'2026-06-23'" in r["sql"]


def test_csv_neutralises_formulas_and_quotes():
    res = {"spec": {"group_by": "customer"}, "metric_label": "Volume",
           "rows": [{"group": "=HYPERLINK(\"x\")", "value": 1.5}]}
    assert engine.to_csv(res).splitlines()[1].startswith('"\'=HYPERLINK(""x"")"')


def test_failure_rate_story_is_in_the_data():
    rows = engine.answer("failure rate by rail, last 30 days", "t_halcyon")["rows"]
    assert rows[0]["group"] == "ach" and rows[0]["value"] > 15
