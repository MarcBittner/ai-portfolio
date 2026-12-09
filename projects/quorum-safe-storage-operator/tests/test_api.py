from fastapi.testclient import TestClient

from qsop.api import app

client = TestClient(app)


def test_pages_and_eval():
    assert client.get("/health").status_code == 200
    assert "Quorum-safe" in client.get("/").text
    assert len(client.get("/api/drills").json()) == 7
    assert client.get("/api/eval").json()["gate"] == "pass"


def test_apply_needs_a_person_and_a_safe_plan():
    plan = {"drill": "pod-crash", "steps": ["restart store-1"]}
    assert client.post("/api/apply", json=plan).status_code == 403
    bad = {"drill": "pod-crash", "steps": ["rebuild store-0"], "approver": "a"}
    assert client.post("/api/apply", json=bad).status_code == 409
    ok = client.post("/api/apply", json={**plan, "approver": "a"}).json()
    assert ok["recovered"] and ok["audit"]["hash"]


def test_without_a_gateway_the_search_plan_is_labelled(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/propose/upgrade").json()
    assert r["error"] and r["source"].startswith("verified search") and r["plan"]
    assert client.post("/api/review/force-when-stuck/model").json()["ok"] is False
