from fastapi.testclient import TestClient

from cdpcd import domain
from cdpcd.api import app
from cdpcd.engine import reference_plan

client = TestClient(app)
SID = next(iter(domain.SCENARIOS))


def test_pages_and_eval():
    assert client.get("/health").status_code == 200
    assert domain.TITLE in client.get("/").text or client.get("/").status_code == 200
    assert len(client.get("/api/meta").json()["scenarios"]) == len(domain.SCENARIOS)
    assert client.get("/api/eval").json()["gate"] == "pass"


def test_apply_needs_a_person_and_a_safe_plan():
    plan = list(reference_plan("", SID))
    assert client.post("/api/apply", json={"scenario": SID, "steps": plan}).status_code == 403
    bad = {"scenario": SID, "steps": list(domain.SCENARIOS[SID].tempting), "approver": "a"}
    assert client.post("/api/apply", json=bad).status_code == 409
    ok = client.post("/api/apply", json={"scenario": SID, "steps": plan, "approver": "a"}).json()
    assert ok["recovered"] and ok["audit"]["hash"]


def test_without_a_gateway_the_search_plan_is_labelled(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post(f"/api/propose/{SID}").json()
    assert r["error"] and r["source"].startswith("verified search") and r["plan"]
