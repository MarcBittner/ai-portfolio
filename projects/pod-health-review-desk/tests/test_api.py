import pytest
from fastapi.testclient import TestClient

from pod_health.api import app

c = TestClient(app)


@pytest.fixture(autouse=True)
def _offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_health_and_index():
    assert c.get("/health").json()["ok"]
    assert "pod-health-review-desk" in c.get("/").text


def test_scan_counts():
    a = c.post("/api/scan", json={"verifier": False}).json()
    b = c.post("/api/scan", json={"verifier": True}).json()
    assert a["raw"] == 9 and a["verified"] == 5 and len(b["findings"]) == 5


def test_memo_flow_and_refusal():
    h = {"x-session": "t1"}
    assert c.post("/api/memo/send", json={"approver": "manager"}, headers=h).status_code == 409
    m = c.post("/api/memo/draft", headers=h).json()
    assert m["summary"]["tier"] == "offline" and len(m["findings"]) == 5
    assert c.post("/api/memo/send", json={"approver": "elena"}, headers=h).status_code == 403
    assert c.post("/api/memo/send", json={"approver": "manager"}, headers=h).status_code == 200
    assert c.get("/api/audit", headers=h).json()["chain_ok"]


def test_review_endpoints():
    r = c.post("/api/review/draft", json={"name": "marcus"}).json()
    assert r["check"]["ok"] and r["draft"]["tier"] == "offline"
    bad = c.post("/api/review/check", json={"who": "tomas", "text": "Tomas has an attitude problem."}).json()
    assert not bad["ok"]
    assert c.post("/api/review/draft", json={"name": "nobody"}).status_code == 404


def test_gate_explain():
    r = c.post("/api/gate/explain", json={"name": "prompt v4"}).json()
    assert r["row"]["decision"] == "hold" and "15.0" in r["text"]
    assert c.post("/api/gate/explain", json={"name": "x"}).status_code == 404


def test_eval_endpoint():
    assert c.get("/api/eval").json()["pass"]
