import pytest

from pipe_ops import query
from pipe_ops.events import generate


@pytest.fixture(scope="module")
def ev():
    return generate("bad-deploy", 0)


def test_group_by_sorted_and_limited(ev):
    r = query.run(ev, {"calc": "count", "group_by": ["region"], "limit": 2})
    assert len(r["rows"]) == 2
    assert r["rows"][0]["value"] >= r["rows"][1]["value"]


def test_windows_split_at_the_incident_start(ev):
    base = query.run(ev, {"calc": "count", "window": "baseline"})["n"]
    inc = query.run(ev, {"calc": "count", "window": "incident"})["n"]
    assert base + inc == query.run(ev, {"calc": "count", "window": "all"})["n"]


def test_where_operators(ev):
    n_in = query.run(ev, {"where": [{"col": "region", "op": "in",
                                     "val": ["us-east4", "us-west1"]}]})["n"]
    n_ne = query.run(ev, {"where": [{"col": "region", "op": "!=", "val": "us-central1"}]})["n"]
    assert n_in == n_ne


@pytest.mark.parametrize("bad", [
    {"calc": "sum"}, {"window": "yesterday"}, {"group_by": ["batch_id"]},
    {"where": [{"col": "password", "op": "="}]},
    {"where": [{"col": "region", "op": "like"}]}, {"limit": "many"}, [],
])
def test_invalid_specs_are_rejected(bad):
    with pytest.raises(query.QueryError):
        query.validate(bad)


def test_limit_is_capped():
    assert query.validate({"limit": 9999})["limit"] == 50


def test_cost_per_min_normalises_by_window_length(ev):
    base = query.run(ev, {"calc": "cost_per_min", "window": "baseline"})
    inc = query.run(ev, {"calc": "cost_per_min", "window": "incident"})
    total = sum(e["cost_usd"] for e in ev if e["ts"] < 2400)
    assert abs(base["rows"][0]["value"] - round(total / 40, 4)) < 1e-4
    assert inc["rows"][0]["value"] > 0


def test_promql_rendering_for_each_calc(ev):
    r = query.run(ev, {"calc": "p95", "group_by": ["node_pool"],
                       "where": [{"col": "stage", "op": "=", "val": "ingest"}]})
    assert r["promql"].startswith("histogram_quantile(0.95, sum by (node_pool, le)")
    assert 'stage="ingest"' in r["promql"]
    assert "failed_total" in query.run(ev, {"calc": "error_rate"})["promql"]
    assert "* 60" in query.run(ev, {"calc": "cost_per_min"})["promql"]
