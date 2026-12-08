from fastapi.testclient import TestClient

from gamefleet import gateway
from gamefleet.api import app

c = TestClient(app)


def test_health_and_config():
    assert c.get("/health").json()["status"] == "ok"
    cfg = c.get("/api/config").json()
    assert set(cfg["scenarios"]) == {"steady", "viral", "evening"} and len(cfg["incidents"]) == 3


def test_simulate_presets_and_custom_policy():
    n = c.post("/api/simulate", json={"scenario": "viral", "preset": "naive"}).json()
    assert not n["pass"] and n["metrics"]["games_killed"] > 0 and "verified_by: simulator (FAIL)" in n["runbook"]
    d = c.post("/api/simulate", json={"scenario": "viral", "preset": "default"}).json()
    assert d["pass"]
    assert c.post("/api/simulate", json={"scenario": "viral", "policy": {"target_util": 5}}).status_code == 422
    assert c.post("/api/simulate", json={"scenario": "nope"}).status_code == 404


def test_propose_offline_labels_code_tuner():
    r = c.post("/api/propose", json={"scenario": "steady"}).json()
    assert r["proposal"]["source"] == "code_tuner" and r["proposal"]["tier"] == "offline"
    assert r["code_tuner"]["pass"] and "runbook: game-fleet-rollout" in r["runbook"]


def test_propose_model_policy_is_graded(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ('{"target_util":0.7,"scale_in":"terminate","drain_deadline_min":1}', "fallback", "Qwen on CPU"))
    r = c.post("/api/propose", json={"scenario": "steady", "engine": "llm"}).json()
    assert r["proposal"]["source"] == "model" and r["proposal"]["tier"] == "fallback"
    assert not r["model"]["pass"] and r["model"]["metrics"]["games_killed"] > 0


def test_propose_rejects_bad_model_output(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ('{"target_util": 7}', "fallback", ""))
    r = c.post("/api/propose", json={"scenario": "steady", "engine": "llm"}).json()
    assert r["proposal"]["source"] == "code_tuner" and "rejected" in r["proposal"]["note"]


def test_propose_gateway_down_falls_back_labelled(monkeypatch):
    def boom(*a, **k):
        raise gateway.GatewayError("URLError")
    monkeypatch.setattr(gateway, "chat", boom)
    r = c.post("/api/propose", json={"scenario": "steady", "engine": "llm"}).json()
    assert "unavailable" in r["proposal"]["note"] and r["proposal"]["source"] == "code_tuner"


def test_triage_offline_and_model_checks(monkeypatch):
    r = c.post("/api/triage", json={"incident": "bot-flood"}).json()
    assert r["answer"]["source"] == "offline" and r["answer"]["agrees"]
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("ROOT CAUSE: invented [z9]\nNEXT: x", "fallback", ""))
    r = c.post("/api/triage", json={"incident": "bot-flood", "engine": "llm"}).json()
    assert r["answer"]["source"] == "offline" and "rejected" in r["answer"]["note"]
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("ROOT CAUSE: bots [e1] [m1]\nNEXT: turnstile", "fallback", "lbl"))
    r = c.post("/api/triage", json={"incident": "bot-flood", "engine": "llm"}).json()
    assert r["answer"]["source"] == "model" and r["answer"]["agrees"]


def test_incident_endpoint_hides_labels():
    j = c.get("/api/incident/pg-slots").json()
    assert all(set(e) == {"id", "src", "text"} for e in j["evidence"])
    assert c.get("/api/incident/zz").status_code == 404


def test_prewarm_requests_match_what_the_app_sends(monkeypatch):
    from gamefleet import prewarm
    seen = []
    monkeypatch.setattr(gateway, "chat", lambda s, p, v, max_tokens=300: (seen.append((s, p, max_tokens)), ("{}", "t", ""))[1])
    for sc in ("steady", "viral", "evening"):
        c.post("/api/propose", json={"scenario": sc, "engine": "llm"})
    for i in ("pg-slots", "bot-flood", "nats-slow"):
        c.post("/api/triage", json={"incident": i, "engine": "llm"})
    want = {(m["messages"][0]["content"], m["messages"][1]["content"], m["max_tokens"]) for m in prewarm.lines()}
    assert want == set(seen)
