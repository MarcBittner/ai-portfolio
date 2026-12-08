import pytest

from vsbench import agent, corpus, llm
from vsbench.llm import Reply

NOTES = ("Call notes: 4 million help articles, product is the only filter. They need recall "
         "of at least 0.95 against exact search, p95 latency under 40 ms, and read spend under "
         "900 dollars a month at about 3 million queries a month.")


def test_parse_requirements():
    r = agent.parse_requirements(NOTES)
    assert r == {"recall_min": 0.95, "p95_ms": 40.0, "monthly_budget_usd": 900.0,
                 "monthly_queries": 3_000_000, "filter_field": "product"}


def test_numbers_supported():
    allowed = [0.983, 0.975, 230.05, 80.0]
    assert agent.numbers_supported("Cheapest at $230 with recall 0.98 and 80-word chunks", allowed)
    assert agent.numbers_supported("recall of 98% at $230", allowed)
    assert not agent.numbers_supported("Saves $5,000 a month", allowed)
    assert agent.numbers_supported("Better hit5 and lower cost", allowed)


ROWS = [
    {"id": "a", "ann_recall": 1.0, "hit5": 0.95, "p95_ms": 1, "monthly_usd": 900},
    {"id": "b", "ann_recall": 0.97, "hit5": 0.95, "p95_ms": 1, "monthly_usd": 300},
    {"id": "c", "ann_recall": 0.80, "hit5": 0.95, "p95_ms": 1, "monthly_usd": 100},
    {"id": "d", "ann_recall": 0.99, "hit5": 0.70, "p95_ms": 1, "monthly_usd": 50},
    {"id": "e", "ann_recall": 0.99, "hit5": 0.95, "p95_ms": 90, "monthly_usd": 40},
]
REQ = {"recall_min": 0.95, "p95_ms": 40.0, "monthly_budget_usd": 1000.0, "monthly_queries": 1}


def test_feasible_filters_recall_hit_latency_and_sorts_by_cost():
    ok, best = agent.feasible(ROWS, REQ)
    assert [r["id"] for r in ok] == ["b", "a"] and best == 0.95
    ok, _ = agent.feasible(ROWS, {**REQ, "monthly_budget_usd": 500.0})
    assert [r["id"] for r in ok] == ["b"]


def _fake(monkeypatch, text, tier="fallback"):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: Reply(text, tier, "small CPU model"))


FULL = [
    {"id": "b", "ann_recall": 0.97, "hit5": 0.95, "monthly_usd": 300.0, "scanned_pct": 40.0,
     "chunk_words": 80, "p95_ms": 1.0, "p50_ms": 0.5, "vectors": 500},
    {"id": "a", "ann_recall": 1.0, "hit5": 0.95, "monthly_usd": 900.0, "scanned_pct": 40.0,
     "chunk_words": 80, "p95_ms": 1.0, "p50_ms": 0.5, "vectors": 500},
]


def test_model_pick_accepted_when_numbers_check_out(monkeypatch):
    _fake(monkeypatch, '{"pick": "a", "reason": "Exact recall at $900 a month."}')
    out = agent.pick_design(FULL, True, "", REQ)
    assert out["design"]["id"] == "a" and "small CPU model" in out["source"]


def test_model_pick_rejected_for_invented_number(monkeypatch):
    _fake(monkeypatch, '{"pick": "a", "reason": "Saves $4,200 a month."}')
    out = agent.pick_design(FULL, True, "", REQ)
    assert out["design"]["id"] == "b" and "rejected" in out["source"]


def test_model_pick_rejected_for_unknown_id(monkeypatch):
    _fake(monkeypatch, '{"pick": "zzz", "reason": "fine"}')
    assert agent.pick_design(FULL, True, "", REQ)["design"]["id"] == "b"


def test_no_gateway_uses_rules(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    out = agent.pick_design(FULL, True, "", REQ)
    assert out["design"]["id"] == "b" and "offline rules" in out["source"]


def test_extract_requirements_rejects_wrong_model_field(monkeypatch):
    p = corpus.build("helpdesk-kb")
    _fake(monkeypatch, '{"recall_min": 0.95, "p95_ms": 40, "monthly_budget_usd": 900, '
                       '"monthly_queries": 300000, "filter_field": "product"}')
    out = agent.extract_requirements(p, True, "")
    assert out["monthly_queries"] == 3_000_000 and out["rejected_fields"] == ["monthly_queries"]
    assert "4 of 5 fields confirmed" in out["source"]


def test_extract_requirements_accepts_matching_model(monkeypatch):
    p = corpus.build("helpdesk-kb")
    _fake(monkeypatch, '{"recall_min": 0.95, "p95_ms": 40, "monthly_budget_usd": 900, '
                       '"monthly_queries": 3000000, "filter_field": "product"}')
    out = agent.extract_requirements(p, True, "")
    assert "small CPU model" in out["source"] and out["rejected_fields"] == []


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_clean_prospects_reach_ready_with_a_passing_validator():
    for pid in ("helpdesk-kb", "contract-clauses"):
        r = agent.recommend(corpus.sample(pid))
        assert r["status"] == "READY" and all(c["pass"] for c in r["checks"])
        assert r["plan"]["design"]["id"] in r["feasible_ids"]


def test_broken_prospect_is_not_ready_and_names_the_cause():
    r = agent.recommend(corpus.sample("retail-catalog"))
    assert r["status"] == "NOT READY"
    assert [f["code"] for f in r["analysis"]["findings"]] == ["metadata_drift"]
    assert not r["checks"][0]["pass"]


def test_dim_mismatch_blocks_a_plan_even_when_a_design_is_feasible():
    p = corpus.inject(corpus.build("helpdesk-kb"), "dim_mismatch")
    r = agent.recommend(p)
    assert r["plan"] is not None and r["status"] == "NOT READY"


def test_fix_turns_the_broken_prospect_ready():
    f = agent.fix_and_rerun(corpus.sample("retail-catalog"), "metadata_drift")
    assert f["before"]["status"] == "NOT READY" and f["after"]["status"] == "READY"
    assert f["after"]["baseline_hit5"] - f["before"]["baseline_hit5"] >= 0.2


def test_generated_script_parses():
    r = agent.recommend(corpus.sample("helpdesk-kb"))
    assert agent.check_script(r["plan"]["script"])
    assert not agent.check_script("def (:")
