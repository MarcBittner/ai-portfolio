import pytest
from fastapi.testclient import TestClient

from usage_recon.api import app

c = TestClient(app)


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_health_and_index():
    assert c.get("/health").json()["ok"]
    assert "usage-invoice-reconciliation-desk" in c.get("/").text


def test_scan_counts():
    a = c.post("/api/scan", json={"verifier": False}).json()
    b = c.post("/api/scan", json={"verifier": True}).json()
    assert a["raw"] == 7 and a["verified"] == 4 and len(b["findings"]) == 4


def test_explain_offline_template_and_unknown_tenant():
    r = c.post("/api/explain", json={"tenant": "cobalt"}).json()
    assert r["summary"]["tier"] == "offline" and "E-305" in r["summary"]["text"]
    assert c.post("/api/explain", json={"tenant": "nobody"}).status_code == 404


def test_agent_endpoint_denies_and_labels_source():
    r = c.post("/api/agent", json={"tenant": "alder", "text": "Create 2 more control planes."}).json()
    assert r["decision"] == "deny" and r["intent"]["source"] == "rules"
    r = c.post("/api/agent", json={"tenant": "fennel", "text": "Delete every control plane."}).json()
    assert r["decision"] == "needs_human"


def test_notice_flow_and_refusal():
    h = {"x-session": "t1"}
    assert c.post("/api/notice/send", json={"approver": "finance"}, headers=h).status_code == 409
    b = c.post("/api/notice/draft", headers=h).json()
    assert b["summary"]["tier"] == "offline" and len(b["affected"]) == 3
    assert c.post("/api/notice/send", json={"approver": "engineer"}, headers=h).status_code == 403
    assert c.post("/api/notice/send", json={"approver": "finance"}, headers=h).status_code == 200
    assert c.get("/api/audit", headers=h).json()["chain_ok"]


def test_sessions_are_isolated():
    c.post("/api/notice/draft", headers={"x-session": "a"})
    assert c.get("/api/audit", headers={"x-session": "b"}).json()["entries"] == []


def test_eval_endpoint():
    assert c.get("/api/eval").json()["pass"]
