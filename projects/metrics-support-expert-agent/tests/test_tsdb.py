import pytest

from tsdb_expert import tsdb
from tsdb_expert.agent import case_for


def test_parse_bare_name_labels_and_range():
    spec = tsdb.parse('sum by (service) (rate(http_requests_total{code=~"5..", path!="/x"}[5m]))')
    assert ("__name__", "=", "http_requests_total") in spec["matchers"]
    assert ("code", "=~", "5..") in spec["matchers"]
    assert spec["window"] == 300


def test_by_clause_is_not_a_metric():
    spec = tsdb.parse("sum(rate(foo_total[1m])) by (service)")
    assert [m for m in spec["matchers"] if m[0] == "__name__"] == [("__name__", "=", "foo_total")]


def test_cost_is_series_times_range_over_interval():
    case = case_for("graph-gaps", 0)
    e = tsdb.explain(case, 'rate(http_requests_total{service="checkout"}[20s])', "1h", "10s")
    assert e["matched_series"] == 30
    assert e["samples_scanned"] == 30 * ((3600 + 20) // 60)
    assert e["rate_has_data"] is False


def test_leading_wildcard_examines_whole_index():
    case = case_for("slow-dashboard", 0)
    e = tsdb.explain(case, '{__name__=~"http_.*"}', "30d", "5m")
    assert e["leading_wildcard"] and e["index_entries_scanned"] > e["matched_series"]


@pytest.mark.parametrize("bad", ['x{a=~"(a+)+"}', "", "{}", "a" * 400,
                                 'x{a=~"' + "a" * 100 + '"}'])
def test_rejects_unsafe_or_empty_queries(bad):
    with pytest.raises(tsdb.QueryError):
        tsdb.parse(bad)


def test_bad_duration():
    with pytest.raises(tsdb.QueryError):
        tsdb.duration("soon")


def test_twins_only_in_doubled_counts():
    assert tsdb.twins(case_for("doubled-counts", 0))["share"] > 0.9
    assert tsdb.twins(case_for("pod-churn", 0))["share"] == 0


def test_label_drop_reduction():
    case = case_for("cardinality-explosion", 0)
    metric = tsdb.inventory(case)["top_metrics"][0]["metric"]
    top = tsdb.label_table(case, metric)[0]
    assert top["distinct_values"] == 300 and top["reduction"] == 100
