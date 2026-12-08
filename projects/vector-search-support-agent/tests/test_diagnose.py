import pytest

from vsearch_agent import customers as C
from vsearch_agent import diagnose as D


@pytest.fixture(params=C.KINDS)
def kind(request):
    return request.param


def test_each_guided_customer_gets_the_right_cause(kind):
    cust = C.customer(kind, 0)
    assert D.analyze(cust)["diagnosis"]["cause"] == cust["fault"]


def test_diagnoser_never_reads_the_fault_label(kind):
    cust = dict(C.customer(kind, 0))
    cust["fault"] = "something_else"
    assert D.analyze(cust)["diagnosis"]["cause"] == kind


def test_fix_is_verified_and_ready_only_when_validator_passes(kind):
    a = D.analyze(C.customer(kind, 0))
    assert a["fix"]["ready"] is a["fix"]["validator"]["passed"] is True
    assert (a["fix"]["docs_example"] is not None) is a["fix"]["ready"]


def test_naive_fix_is_rejected_and_publishes_nothing(kind):
    if kind == "healthy":
        pytest.skip("no fault to fix")
    cust = C.customer(kind, 0)
    q = {**cust["query"], **cust["naive"].get("query", {})}
    cfg = {**cust["index"], **cust["naive"].get("index", {})}
    assert not D.validate(cust, q, cfg)["passed"]


def test_unchanged_query_fails_the_validator_for_every_faulty_customer():
    for kind in C.KINDS[1:]:
        cust = C.customer(kind, 0)
        assert not D.validate(cust, cust["query"], cust["index"])["passed"], kind


def test_starvation_evidence_is_the_reproduction_and_the_prefilter_probe():
    a = D.analyze(C.customer("post_filter_starvation", 0))
    assert a["diagnosis"]["evidence"] == ["e1", "e2"]
    assert a["probes"][0]["result"]["n"] < 10 <= a["probes"][1]["result"]["n"]
    assert a["fix"]["query"]["filter_mode"] == "pre"


def test_metric_fix_changes_the_namespace_not_the_query():
    a = D.analyze(C.customer("metric_mismatch", 0))
    assert a["fix"]["index"]["metric"] == "cosine_distance" and a["fix"]["index"]["normalized"]
    assert a["fix"]["query"] == a["query"]


def test_overfetch_fix_cuts_top_k_and_payload():
    a = D.analyze(C.customer("overfetch_payload", 0))
    q = a["fix"]["query"]
    assert q["top_k"] == 10 and q["include_attributes"] == ["title"]
    assert a["fix"]["validator"]["measured"]["warm_ms"] <= 100


def test_every_risk_cites_a_real_input_and_is_derived_from_it(kind):
    cust = C.customer(kind, 0)
    stats = D.analyze(cust)["probes"][-1]["result"]
    for r in D.risks(cust, stats):
        assert r["value"] == D.resolve(cust, stats, r["source"])
    assert D.risks(C.customer("healthy", 0), D.analyze(C.customer("healthy", 0))["probes"][-1]["result"]) == []


def test_risk_set_depends_on_the_input():
    slow = C.customer("overfetch_payload", 0)
    stats = D.analyze(slow)["probes"][-1]["result"]
    assert {r["source"] for r in D.risks(slow, stats)} >= {"env.namespace_idle_hours", "query.top_k"}
    quiet = {**slow, "env": {**slow["env"], "namespace_idle_hours": 1}}
    assert "env.namespace_idle_hours" not in {r["source"] for r in D.risks(quiet, stats)}


def test_ambiguous_case_is_escalated_not_guessed():
    cust = {**C.customer("healthy", 0), "expect": {**C.customer("healthy", 0)["expect"],
                                                    "min_results": 40}}
    a = D.analyze(cust)
    assert a["diagnosis"]["cause"] == "unclear" and not a["fix"]["ready"]
