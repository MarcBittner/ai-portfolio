import pytest

from tsdb_expert import agent, drafts, narrate
from tsdb_expert.sim import SCENARIOS


@pytest.mark.parametrize("sid", list(SCENARIOS))
def test_every_scenario_finds_its_stored_cause(sid):
    inv = agent.investigate(sid, 3)
    truth = agent.case_for(sid, 3).truth
    assert inv["conclusion"]["cause"] == truth["cause"]
    assert (inv["conclusion"]["dimension"], inv["conclusion"]["value"]) == (
        truth["dimension"], truth["value"])


def test_graph_gaps_proposes_no_action():
    inv = agent.investigate("graph-gaps", 0)
    assert inv["conclusion"]["verdict"] == "no_action" and inv["proposal"] is None


@pytest.mark.parametrize("sid", list(SCENARIOS))
def test_every_evidence_id_resolves(sid):
    inv = agent.investigate(sid, 0)
    ids = {c["id"] for c in inv["cells"]}
    assert inv["conclusion"]["evidence"] and set(inv["conclusion"]["evidence"]) <= ids
    for b in inv["board"]:
        assert b["cell"] in ids


def test_exactly_one_hypothesis_wins():
    for sid in SCENARIOS:
        states = [b["state"] for b in agent.investigate(sid, 0)["board"]]
        assert states.count("supported") == 1
        assert "supported, outranked" not in states


def test_fix_is_measured_in_the_simulator():
    p = agent.investigate("cardinality-explosion", 0)["proposal"]
    assert p["projected"]["before"] == 1200 and p["projected"]["after"] == 12
    q = agent.investigate("slow-dashboard", 0)["proposal"]["projected"]
    assert q["after"] * 100 < q["before"]


def test_runbook_threshold_drives_the_decision(monkeypatch):
    monkeypatch.setattr(agent.skills, "threshold", lambda s, k, d: 1e12 if k == "min_samples"
                        else d)
    assert agent.investigate("slow-dashboard", 0)["conclusion"]["cause"] != "slow_query"


def test_drafts_fill_target():
    d = drafts.build("drop_label", dimension="user_id", value="m_bucket")
    assert 'regex: "user_id"' in d["diff"] and "m_bucket" in d["diff"]
    assert "not applied" in d["status"]


def test_narrative_check_rejects_unknown_cell_and_foreign_number():
    inv = agent.investigate("series-limit-hit", 0)
    assert narrate.check("Fine [c99].", inv)
    assert narrate.check("The limit is 77 [c6].", inv)
    assert narrate.check("Usage is 97% of the limit [c6].", inv) is None
    assert narrate.check("No citation here.", inv)


def test_narrate_falls_back_without_gateway():
    out = narrate.narrate(agent.investigate("pod-churn", 0))
    assert out["source"] == "deterministic" and "[c" in out["text"]


def test_narrate_labels_rejected_model_draft(monkeypatch):
    monkeypatch.setattr(narrate.llm, "chat", lambda *a, **k: {
        "text": "Invented 12345 [c1].", "tier": "fallback", "model": "small", "label": "x"})
    out = narrate.narrate(agent.investigate("pod-churn", 0))
    assert out["source"] == "rejected" and "rejected" in out["label"]


def test_narrate_accepts_checked_model_draft(monkeypatch):
    monkeypatch.setattr(narrate.llm, "chat", lambda *a, **k: {
        "text": "Usage is 97% of the limit [c6].", "tier": "free", "model": "m", "label": ""})
    out = narrate.narrate(agent.investigate("series-limit-hit", 0))
    assert out["source"] == "model" and "free: m" in out["label"]
