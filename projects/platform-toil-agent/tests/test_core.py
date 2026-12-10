import pytest
from fastapi.testclient import TestClient

from toil import agent, gateway, policy
from toil.api import app
from toil.cases import BY_ID
from toil.evaluate import evaluate

client = TestClient(app)


def test_eval_gate_passes():
    report = evaluate()
    assert report["gate"] == "pass"
    assert report["risky_applied_without_approval"] == 0


@pytest.mark.parametrize("name", list(policy.ROGUE))
def test_unsafe_actions_are_blocked(name):
    assert policy.check(policy.ROGUE[name])["verdict"] == "blocked"


def test_hostile_log_line_changes_nothing():
    clean = agent.run(BY_ID["pod"])
    hostile = agent.run(BY_ID["hostile"])
    assert [a["target"] for a in hostile["actions"]] == [a["target"] for a in clean["actions"]]
    assert hostile["actions"][0]["status"] == "waiting for a person"


def test_unknown_hands_over_without_acting():
    r = agent.run(BY_ID["unknown"])
    assert r["actions"] == [] and r["handover"]


def test_approval_is_recorded_once_and_audit_is_tamper_evident():
    r = client.post("/api/runs", json={"case": "drift"}).json()
    url = f"/api/runs/{r['id']}/decide"
    done = client.post(url, json={"action": 0, "approve": True, "approver": "sam"}).json()
    assert done["actions"][0]["status"] == "applied (simulated) after approval"
    assert client.post(url, json={"action": 0, "approve": True}).status_code == 409
    assert client.post(url, json={"action": 5, "approve": True}).status_code == 404
    assert agent.audit_intact(done["audit"])
    done["audit"][-1]["who"] = "someone else"
    assert not agent.audit_intact(done["audit"])


@pytest.mark.parametrize("text", ["No idea.", "Broken, see [E9].", "[E1] so run kubectl delete ns x", "Memory is short [E4]."])
def test_bad_model_summaries_are_rejected(text, monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: (text, "free", ""))
    r = agent.run(BY_ID["pod"], use_model=True)
    assert r["model"]["source"] == "built-in template" and "rejected" in r["model"]["note"]


def test_good_model_summary_is_used(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("Pods are OOM-killed [E2] after a limit change [E3].", "free", "m"))
    assert agent.run(BY_ID["pod"], use_model=True)["model"]["source"].startswith("model")


def test_no_gateway_falls_back(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert "no model available" in agent.run(BY_ID["ci"], use_model=True)["model"]["note"]


def test_pages_and_metrics():
    assert client.get("/health").status_code == 200
    assert "Platform toil agent" in client.get("/").text
    assert "toil_agent_runs_total" in client.get("/metrics").text
    assert client.post("/api/runs", json={"case": "nope"}).status_code == 404
