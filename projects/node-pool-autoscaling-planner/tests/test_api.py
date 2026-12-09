from fastapi.testclient import TestClient

from nodeplan import llm
from nodeplan.api import app

client = TestClient(app)


def scenario(i=0):
    return client.get("/api/scenarios").json()[i]["yaml"]


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Node pool autoscaling planner" in client.get("/").text


def test_approval_gate():
    doc = scenario()
    rev = client.post("/api/analyze", json={"yaml": doc}).json()
    h = rev["plan_hash"]
    assert client.post("/api/approve", json={"yaml": doc, "approver": " ", "plan_hash": h}).status_code == 409
    assert client.post("/api/approve", json={"yaml": doc, "approver": "sam", "plan_hash": "stale"}).status_code == 409
    ok = client.post("/api/approve", json={"yaml": doc, "approver": "sam", "plan_hash": h})
    assert ok.status_code == 200 and "pool/memory" in ok.json()["patch"]


def test_bad_yaml_is_422():
    assert client.post("/api/analyze", json={"yaml": "title: x"}).status_code == 422


def test_explain_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/explain", json={"yaml": scenario()}).json()
    assert r["tier"] == "offline" and "pod-minutes" in r["text"]


def test_invented_numbers_are_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "_gateway", lambda *a: ("You will save 987654 dollars.", "fallback", "small model"))
    r = client.post("/api/explain", json={"yaml": scenario()}).json()
    assert not r["grounded"] and "987654" not in r["text"]
