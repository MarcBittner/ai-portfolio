import numpy as np
import pytest
from helpers import dataset, flat

from pagergate.query import QueryError, evaluate, parse


def values(text, series, full=True):
    return evaluate(parse(text), dataset(series), full)


def test_average_over_window_counts_the_current_minute():
    s = [("lag", {"service": "api"}, np.array([0, 0, 10, 20, 0.0]), "gauge")]
    got = values("avg(last_2m):avg:lag{service:api} > 5", s)[()]
    assert np.isnan(got[0])  # the first window is not full
    assert got[1:].tolist() == [0, 5, 15, 10]


def test_ratio_of_counts_divides_the_window_sums_not_each_minute():
    # Minute 0: 1 of 1 failed. Minute 1: 0 of 99. Summed first: 1 / 100. Minute by minute it would average 50 %.
    s = [("err", {}, np.array([1.0, 0]), "count"), ("hit", {}, np.array([1.0, 99]), "count")]
    got = values("sum(last_2m):sum:err{*}.as_count() / sum:hit{*}.as_count() * 100 > 5", s)[()]
    assert got[1] == pytest.approx(1.0)


def test_as_rate_divides_minute_by_minute_and_then_aggregates():
    s = [("err", {}, np.array([1.0, 0]), "count"), ("hit", {}, np.array([1.0, 99]), "count")]
    got = values("avg(last_2m):sum:err{*}.as_rate() / sum:hit{*}.as_rate() * 100 > 5", s)[()]
    assert got[1] == pytest.approx(50.0)


def test_as_rate_is_per_second():
    s = [("hit", {}, flat(3, 120), "count")]
    assert values("max(last_1m):sum:hit{*}.as_rate() > 5", s)[()][0] == 2


def test_group_by_keeps_each_group_apart():
    s = [("err", {"site": "a"}, flat(4, 0), "count"), ("err", {"site": "b"}, flat(4, 8), "count")]
    got = values("sum(last_2m):sum:err{*} by {site}.as_count() > 5", s)
    assert got[("a",)][3] == 0 and got[("b",)][3] == 16


def test_scope_filters_and_excludes():
    s = [("x", {"service": "api", "env": "prod"}, flat(2, 1), "gauge"),
         ("x", {"service": "api", "env": "dev"}, flat(2, 9), "gauge"),
         ("x", {"service": "web", "env": "prod"}, flat(2, 5), "gauge")]
    assert values("max(last_1m):sum:x{service:api,!env:dev} > 0", s)[()][1] == 1
    assert values("max(last_1m):sum:x{service:*} > 0", s)[()][1] == 15


def test_a_gap_is_no_data_and_a_full_window_is_required_only_when_asked():
    s = [("x", {}, np.array([1, np.nan, 3, 5.0]), "gauge")]
    q = "avg(last_2m):avg:x{*} > 0"
    assert np.isnan(values(q, s)[()]).tolist() == [True, True, True, False]
    assert values(q, s, full=False)[()].tolist() == [1, 1, 3, 4]


def test_default_zero_fills_the_gap():
    s = [("x", {}, np.array([1, np.nan]), "gauge")]
    assert values("min(last_1m):default_zero(avg:x{*}) < 1", s)[()].tolist() == [1, 0]


@pytest.mark.parametrize("bad, says", [
    ("avg(last_5m):avg:x{*}", "comparison"),
    ("avg(last_5m):anomalies(avg:x{*}, 'basic', 2) > 1", "anomalies"),
    ("avg(last_xm):avg:x{*} > 1", "window"),
    ("avg(last_9999h):avg:x{*} > 1", "window"),
    ("change(avg(last_5m),last_1h):avg:x{*} > 1", "change"),
    ("avg(last_5m):x{*} > 1", "avg:"),
    ("avg(last_5m):avg:x{*} > 1 > 2", "threshold"),
    ("avg(last_5m):avg:x{a:b OR c:d} > 1", "scope"),
    ("", "empty"),
    ("avg(last_5m):" + "(" * 5000 + "avg:x{*} > 1", "long"),
    ("avg(last_5m):" + "(" * 900 + "avg:x{*} > 1", "brackets"),
])
def test_what_cannot_be_replayed_is_said_and_never_guessed(bad, says):
    with pytest.raises(QueryError) as e:
        parse(bad)
    assert says in str(e.value)


def test_a_metric_nobody_sends_is_an_error():
    with pytest.raises(QueryError, match="nope"):
        values("avg(last_1m):avg:nope{*} > 1", [("x", {}, flat(2, 1), "gauge")])
