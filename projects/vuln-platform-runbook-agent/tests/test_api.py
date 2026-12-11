import pytest
from fastapi.testclient import TestClient

from vulnops import gateway
from vulnops.api import app

c = TestClient(app)


def test_health_and_list():
    assert c.get("/health").json()["status"] == "ok"
    assert len(c.get("/api/incidents").json()) == 12


def test_incident_view_is_redacted():
    d = c.get("/api/incidents/oom-1").json()
    assert d["redactions"] and "eyJ" not in str(d["evidence"])


def test_analyze_offline_oom():
    d = c.post("/api/analyze", json={"incident_id": "oom-1"}).json()
    assert d["cause"] == "bad_config_change" and d["culprit"] and d["narrative"]["source"] == "offline"
    assert d["slo"]["severity"] == "page"
    assert any(p["command"].startswith("git revert d3f9a10") for p in d["proposals"])
    assert "Postmortem draft" in d["postmortem"]


def test_unknown_incident_404():
    assert c.post("/api/analyze", json={"incident_id": "nope"}).status_code == 404


def test_llm_engine_accepts_valid_and_rejects_invalid(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("ROOT CAUSE: limit cut [e5].\nCMD: kubectl -n ingest get pods", "fallback", "small model"))
    d = c.post("/api/analyze", json={"incident_id": "oom-1", "engine": "llm"}).json()
    assert d["narrative"]["source"] == "model" and d["narrative"]["tier"] == "fallback"
    assert any(p["source"] == "model" for p in d["proposals"])
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("It was DNS [e99].\nCMD: kubectl delete ns prod", "fallback", "small model"))
    d = c.post("/api/analyze", json={"incident_id": "oom-1", "engine": "llm"}).json()
    assert d["narrative"]["source"] == "offline" and "rejected" in d["narrative"]["note"]
    assert all(p["source"] != "model" for p in d["proposals"])


def test_llm_down_falls_back(monkeypatch):
    def boom(*a, **k):
        raise gateway.GatewayError("timeout")
    monkeypatch.setattr(gateway, "chat", boom)
    d = c.post("/api/analyze", json={"incident_id": "cert-1", "engine": "llm"}).json()
    assert d["narrative"]["source"] == "offline" and "unavailable" in d["narrative"]["note"]


@pytest.mark.parametrize("cmd,status", [("kubectl delete namespace prod", "blocked"),
                                        ("git revert d3f9a10 --no-edit", "dry_run_ok"),
                                        ("terraform apply -var a=b", "needs_second_approver")])
def test_approve_gate_and_audit(cmd, status):
    r = c.post("/api/approve", json={"incident_id": "oom-1", "command": cmd}).json()
    assert r["status"] == status
    assert c.get("/api/audit").json()[0]["command"] == cmd


def test_eval_endpoint():
    d = c.get("/api/eval").json()
    assert d["overall"]["cause_accuracy"] >= d["baseline"]["cause_accuracy"]


def test_model_command_for_wrong_namespace_is_not_proposed(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("ROOT CAUSE: limit [e5]\nCMD: kubectl -n web rollout undo deploy/x", "fallback", "s"))
    d = c.post("/api/analyze", json={"incident_id": "oom-1", "engine": "llm"}).json()
    assert all(p["source"] != "model" for p in d["proposals"])
