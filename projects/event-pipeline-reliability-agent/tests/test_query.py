import pytest

from pipewatch import query
from pipewatch.events import generate


@pytest.fixture(scope="module")
def ev():
    return generate("schema-regression", 0)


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
                                     "val": ["us-east-1", "us-west-2"]}]})["n"]
    n_ne = query.run(ev, {"where": [{"col": "region", "op": "!=", "val": "eu-west-1"}]})["n"]
    assert n_in == n_ne


@pytest.mark.parametrize("bad", [
    {"calc": "sum"}, {"window": "yesterday"}, {"group_by": ["trace_id"]},
    {"where": [{"col": "password", "op": "="}]},
    {"where": [{"col": "region", "op": "like"}]}, {"limit": "many"}, [],
])
def test_invalid_specs_are_rejected(bad):
    with pytest.raises(query.QueryError):
        query.validate(bad)


def test_limit_is_capped():
    assert query.validate({"limit": 9999})["limit"] == 50


def test_min_n_hides_tiny_groups(ev):
    allg = query.run(ev, {"calc": "drop_rate", "group_by": ["project_id"], "limit": 50})
    big = query.run(ev, {"calc": "drop_rate", "group_by": ["project_id"], "limit": 50,
                         "min_n": 5})
    assert big["groups"] < allg["groups"]
    assert all(r["n"] >= 5 for r in big["rows"])
