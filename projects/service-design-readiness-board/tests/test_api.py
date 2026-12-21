from fastapi.testclient import TestClient

from sdrb import api, brief, checks


def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    return TestClient(api.app)


def test_health_and_page(monkeypatch):
    c = client(monkeypatch)
    assert c.get("/health").json()["status"] == "ok"
    assert "Service design readiness board" in c.get("/").text


def test_review_plan_note(monkeypatch):
    c = client(monkeypatch)
    facts = c.get("/api/samples").json()["samples"][0]["facts"]
    assert c.post("/api/review", json={"facts": facts}).json()["verdict"] == "HOLD"
    assert c.post("/api/plan", json={"facts": facts}).json()["critical_path_days"] > 0
    n = c.post("/api/note", json={"facts": facts, "label": "draft"}).json()
    assert n["source"].startswith("rules-written") and "hold" in n["text"].lower()


def test_capacity_and_decision(monkeypatch):
    c = client(monkeypatch)
    assert c.post("/api/capacity", json={"peak_rps": 800}).json()["service_nodes"] == 12
    assert c.post("/api/capacity", json={"peak_rps": -1}).status_code == 422
    d = c.get("/api/samples").json()["decision"]
    assert c.post("/api/decision", json={"decision": d}).json()["accepted"]
    assert not c.post("/api/decision", json={"decision": {**d, "owner": "Nobody"}}).json()["accepted"]


def test_number_validator_rejects_invented_figures():
    allowed = brief.numbers("Verdict: HOLD (score 9) 24")
    assert brief.valid("Score 9 of 24.", allowed)
    assert not brief.valid("Score 17 of 24.", allowed)
    assert checks.review({})["checks_run"] == 23
