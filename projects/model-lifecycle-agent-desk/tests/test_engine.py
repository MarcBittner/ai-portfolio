import pytest

from lifecycle_desk import engine, evaluate
from lifecycle_desk.data import RELEASES


@pytest.mark.parametrize("rel", RELEASES, ids=lambda r: r["id"])
def test_gate_matches_label(rel):
    assert engine.decide(rel)["verdict"] == rel["label"]


def test_gate_overrules_optimistic_agent_on_cost():
    out = engine.run("catalog-rag-embedding-v3")
    assert out["agent"]["proposal"] == "promote" and out["final"] == "hold" and not out["accepted"]
    assert any("budget" in r for r in out["gate"]["reasons"])


def test_locale_regression_in_canary_rolls_back_though_headline_passes():
    out = engine.run("review-summarizer-v4")
    assert out["agent"]["proposal"] == "promote" and out["final"] == "rollback"
    assert any("locale zh" in r for r in out["gate"]["reasons"])


def test_missing_regional_signoff_names_the_wait():
    out = engine.run("recommendation-rerank-v2")
    assert out["final"] == "hold"
    assert any("China" in r and "13 h" in r for r in out["gate"]["reasons"])


def test_eval_gate_passes():
    r = evaluate.report()
    assert r["gate"] and r["agent_correct"] < r["n"]
