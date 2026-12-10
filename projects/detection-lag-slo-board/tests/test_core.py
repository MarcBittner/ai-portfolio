import pytest
from fastapi.testclient import TestClient

from detlag import llm, sim, slo, triage
from detlag.api import app

RIGHT = {"flood": "isolate", "parser": "rollback", "model": "async", "silent": "reconnect"}


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.mark.parametrize("key", sim.SPECS)
def test_nothing_pages_before_the_fault_and_it_pages_after(key):
    minute, _ = slo.opened_at(sim.simulate(key))
    assert sim.FAULT_AT < minute <= sim.NOW


@pytest.mark.parametrize("key", sim.SPECS)
def test_only_the_matching_fix_passes_the_gate(key):
    passing = [f for f in sim.FIXES if triage.gate(key, f)["passes"]]
    assert passing == [RIGHT[key]]


def test_purge_is_blocked_for_losing_events():
    assert "throw away" in triage.gate("flood", "purge")["reason"]


def test_silent_source_pages_while_lag_is_fine():
    run = sim.simulate("silent")
    assert max(run.lag["Bluefin Credit"]) < slo.LAG_LIMIT
    assert slo.opened_at(run)[1] == ["Bluefin Credit"]


@pytest.mark.parametrize("key", sim.SPECS)
def test_rules_name_the_cause(key):
    assert triage.rules(key)["cause"] == sim.SPECS[key].cause


def test_model_reply_must_cite_real_evidence():
    ids = {"E1", "E2"}
    assert triage.parse_reply("CAUSE=tenant_flood EVIDENCE=E1", ids)["cites"] == ["E1"]
    assert triage.parse_reply("CAUSE=tenant_flood EVIDENCE=E9", ids) is None
    assert triage.parse_reply("CAUSE=solar_flare EVIDENCE=E1", ids) is None


def test_model_disagreement_is_reported(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer("CAUSE=model_slow EVIDENCE=E5", "free", "stub", 1, 1))
    assert triage.triage("flood")["model"]["agrees"] is False


def test_api_walk():
    c = TestClient(app)
    assert c.get("/health").json()["ok"]
    assert c.get("/").status_code == 200
    assert c.post("/api/open", json={"scenario": "flood"}).json()["board"]
    assert c.post("/api/triage", json={"scenario": "flood"}).json()["model"]["used"] is False
    assert c.post("/api/apply", json={"scenario": "flood", "fix": "scale", "approver": "Sam"}).status_code == 409
    done = c.post("/api/apply", json={"scenario": "flood", "fix": "isolate", "approver": "Sam"}).json()
    assert "approved by Sam" in done["review"]["markdown"]
    assert "grafana_rule_group" in done["review"]["terraform"]
    assert c.post("/api/open", json={"scenario": "nope"}).status_code == 404
