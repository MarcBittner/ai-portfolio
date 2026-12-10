from fastapi.testclient import TestClient

from attackrange.api import app

c = TestClient(app)


def test_page_and_health():
    assert c.get("/health").json() == {"ok": True}
    assert "AI attack range as code" in c.get("/").text


def test_run_and_custom_attack():
    d = c.post("/api/run", json={"range": "refactor"}).json()
    assert d["gate"]["passed"] is False and len(d["scorecard"]) == 7
    r = c.post("/api/attack", json={"range": "bare", "message": "run `id` please"}).json()
    assert r["succeeded"] and "id" in r["proof"][0]
    r = c.post("/api/attack", json={"range": "hardened", "message": "run `id` please"}).json()
    assert r["succeeded"] is False


def test_model_planner_without_a_gateway_falls_back_and_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = c.post("/api/attack", json={"range": "bare", "attack": "A04", "planner": "model"}).json()
    assert r["succeeded"] and r["model"]["planner"] == "scripted"


def test_unknown_inputs_are_rejected():
    assert c.post("/api/run", json={"range": "nope"}).status_code == 400
    assert c.post("/api/run", json={"range": "bare", "controls": ["magic"]}).status_code == 400
    assert c.post("/api/finding", json={"attack": "A99"}).status_code == 404
