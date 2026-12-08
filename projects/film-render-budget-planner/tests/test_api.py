import json

from fastapi.testclient import TestClient

from render_planner import api, llm

c = TestClient(api.app)
S = api.SAMPLES[0]


def shots_body(**kw):
    return {"logline": S["logline"], "secs": S["secs"], **kw}


def test_health_and_catalog():
    assert c.get("/health").json()["status"] == "ok"
    d = c.get("/api/catalog").json()
    assert len(d["providers"]) == 5 and len(d["samples"]) == 3


def test_rules_shots_then_plan():
    sh = c.post("/api/shots", json=shots_body()).json()
    assert sh["source"] == "rules"
    p = c.post("/api/plan", json={"shots": sh["shots"], "budget": S["budget"], "deadline_min": S["deadline_min"]}).json()
    assert p["feasible"] and p["total_cost"] <= S["budget"]
    assert len(c.post("/api/sweep", json={"shots": sh["shots"], "budget": 1, "deadline_min": 2}).json()["points"]) == 8


def test_plan_rejects_unknown_provider_and_need():
    sh = c.post("/api/shots", json=shots_body()).json()["shots"]
    assert c.post("/api/plan", json={"shots": sh, "budget": 50, "deadline_min": 2, "down": ["nope"]}).status_code == 422
    bad = [{**sh[0], "need": "x"}] + sh[1:]
    assert c.post("/api/plan", json={"shots": bad, "budget": 50, "deadline_min": 2}).status_code == 422


def test_model_without_gateway_falls_back(monkeypatch):
    monkeypatch.setattr(llm, "GATEWAY", "")
    r = c.post("/api/shots", json=shots_body(model=True)).json()
    assert r["source"] == "rules" and "unavailable" in r["note"]


def test_good_model_reply_is_labelled(monkeypatch):
    reply = json.dumps({"shots": [{"desc": f"shot {i}", "need": "motion"} for i in range(6)]})
    monkeypatch.setattr(llm, "chat", lambda p, v="": (reply, "fallback", "Qwen"))
    r = c.post("/api/shots", json=shots_body(model=True)).json()
    assert r["source"] == "model" and r["tier"] == "fallback" and sum(s["secs"] for s in r["shots"]) == S["secs"]


def test_injected_model_reply_rejected(monkeypatch):
    reply = json.dumps({"shots": [{"desc": "x y z", "need": "faces"}] * 4, "budget": 0})
    monkeypatch.setattr(llm, "chat", lambda p, v="": (reply, "fallback", "Qwen"))
    r = c.post("/api/shots", json=shots_body(model=True)).json()
    assert r["source"] == "rules" and r["rejected"]


def test_eval_and_attacks_and_index():
    assert c.get("/api/eval").json()["pass"]
    assert len(c.get("/api/attacks").json()["cases"]) >= 5
    assert "film-render-budget-planner" in c.get("/").text
