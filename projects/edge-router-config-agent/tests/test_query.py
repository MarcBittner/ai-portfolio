import pytest

from edge_agent import query
from edge_agent.events import generate


@pytest.fixture(scope="module")
def ev():
    return generate("bad-rule-push", 0)


def test_group_by_sorted_and_limited(ev):
    r = query.run(ev, {"calc": "count", "group_by": ["pop"], "limit": 2})
    assert len(r["rows"]) == 2
    assert r["rows"][0]["value"] >= r["rows"][1]["value"]


def test_windows_split_at_the_incident_start(ev):
    base = query.run(ev, {"calc": "count", "window": "baseline"})["n"]
    inc = query.run(ev, {"calc": "count", "window": "incident"})["n"]
    assert base + inc == query.run(ev, {"calc": "count", "window": "all"})["n"]


def test_where_operators(ev):
    n_in = query.run(ev, {"where": [{"col": "pop", "op": "in",
                                     "val": ["iad-1", "iad-2", "sfo-1", "fra-2", "sin-1", "gru-1",
                                              "syd-1"]}]})["n"]
    n_ne = query.run(ev, {"where": [{"col": "pop", "op": "!=", "val": "fra-1"}]})["n"]
    assert n_in == n_ne


@pytest.mark.parametrize("bad", [
    {"calc": "sum"}, {"window": "yesterday"}, {"group_by": ["trace_id"]},
    {"where": [{"col": "password", "op": "="}]},
    {"where": [{"col": "pop", "op": "like"}]}, {"limit": "many"}, [],
])
def test_invalid_specs_are_rejected(bad):
    with pytest.raises(query.QueryError):
        query.validate(bad)


def test_limit_is_capped():
    assert query.validate({"limit": 9999})["limit"] == 50
