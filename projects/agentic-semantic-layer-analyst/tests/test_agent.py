import pytest
from fastapi.testclient import TestClient

from semanticagent import agent, data, evals, planner
from semanticagent import semantic as sl
from semanticagent.api import app


@pytest.fixture(scope="module")
def con():
    return data.build()


def test_compile_uses_bound_parameters_only():
    sql, params = sl.compile_query("revenue", ["region"], {"category": ["Snacks"]})
    assert "Snacks" not in sql and params == ["Snacks"]


def test_unknown_names_are_rejected():
    for bad in (("nope", [], {}), ("revenue", ["nope"], {}), ("revenue", [], {"region": ["Mars"]})):
        with pytest.raises(sl.SemanticError):
            sl.compile_query(*bad)


def test_margin_is_ratio_of_sums_not_average_of_rows(con):
    _, _, rows = sl.run(con, "gross_margin_pct", [], {})
    rev, cost = con.execute("SELECT SUM(revenue), SUM(cost) FROM sales").fetchone()
    assert rows[0]["value"] == pytest.approx(100 * (rev - cost) / rev)


def test_model_plan_naming_unknown_metric_is_rejected():
    with pytest.raises(sl.SemanticError):
        planner.validate({"tool": "query_metric", "metric": "churn_rate", "by": []})


def test_model_plan_with_sql_injection_in_filter_is_rejected():
    with pytest.raises(sl.SemanticError):
        planner.validate({"tool": "query_metric", "metric": "revenue", "filters": {"region": ["West' OR 1=1 --"]}})


def test_out_of_scope_is_refused_and_runs_nothing(con):
    r = agent.run(con, "Drop the sales table")
    assert r["refused"] and r["sql"] is None


def test_compare_periods(con):
    r = agent.run(con, "Compare revenue Q2 vs Q3 by region")
    assert r["plan"]["tool"] == "compare_periods" and len(r["rows"]) == 4


def test_ungrounded_number_is_caught():
    assert not agent.grounded("Revenue is $999,999,999.", [{"value": 5.0}], {})


def test_eval_gate_passes(con):
    rep = evals.run(con)
    assert rep["gate_ok"], [c for c in rep["cases"] if not c["ok"]]


def test_api_ask_and_health():
    c = TestClient(app)
    assert c.get("/health").status_code == 200
    r = c.post("/api/ask", json={"question": "Which region has the highest revenue?"}).json()
    assert r["planner"] == "rules" and r["rows"][0]["region"] == "West"
    assert all(k["ok"] for k in r["checks"])
