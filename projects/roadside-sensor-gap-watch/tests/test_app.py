import json

from fastapi.testclient import TestClient

from gapwatch import domain, evaluate, kit
from gapwatch.api import app

client = TestClient(app)


def test_health_and_meta():
    assert client.get("/health").json()["ok"] is True
    m = client.get("/api/meta").json()
    assert m["scenarios"] and m["fields"] and m["risky"]


def test_board_puts_most_urgent_uncovered_site_first_and_healthy_last():
    sites = client.get("/api/board").json()["sites"]
    assert sites[0]["state"] == "gap visible" or sites[0]["minutes_left"] <= 120
    assert sites[-1]["state"] == "healthy"
    covered = [i for i, s in enumerate(sites) if s["minutes_left"] is not None and s["covered_pct"] >= 80]
    uncovered = [i for i, s in enumerate(sites) if s["minutes_left"] is not None and s["covered_pct"] < 80]
    assert max(uncovered) < min(covered)


def test_diagnosis_separates_dead_camera_from_empty_road():
    base = domain.SCENARIOS[0]["inp"]
    assert domain.diagnose(base) == "link or software hang"
    assert domain.diagnose({**base, "heartbeat": "ok", "road_pct": 3}) == "road is quiet"
    assert domain.diagnose({**base, "heartbeat": "ok"}) == "online but blind"


def test_every_scenario_analyses_and_rule_planner_passes():
    for sc in domain.SCENARIOS:
        inp = domain.normalize(sc["inp"])
        res = kit.judge(inp, domain.rule_proposal(inp))
        assert res["verdict"] == "passed", (sc["label"], res["checks"])
        assert res["after"]["ok"]


def test_blocked_change_cannot_be_approved_and_passing_one_can():
    inp = domain.SCENARIOS[0]["inp"]
    bad = client.post("/api/check", json={"inp": inp, "proposal": domain.RISKY}).json()
    assert client.post(f"/api/approve/{bad['id']}").status_code == 409
    good = client.post("/api/propose", json={"inp": inp, "use_model": False}).json()
    assert good["source"] == "rules" and good["verdict"] == "passed"
    out = client.post(f"/api/approve/{good['id']}").json()
    assert "work_order" in out["artifact"] and out["audit"][-1]["id"] == good["id"]


def test_bad_input_is_422():
    assert client.post("/api/analyze", json={"inp": {"nope": 1}}).status_code == 422


def test_model_unreachable_falls_back_to_rules(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("LLM_TIMEOUT", "1")
    res = kit.propose(domain.normalize(domain.SCENARIOS[0]["inp"]), True)
    assert res["source"] == "rules" and "rule planner" in res["note"]


def test_model_answer_is_validated(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    inp = domain.normalize(domain.SCENARIOS[0]["inp"])
    monkeypatch.setattr(kit, "chat", lambda *a, **k: {"text": json.dumps(domain.RISKY), "tier": "t", "label": "fake"})
    res = kit.propose(inp, True)
    assert res["source"] == "model" and res["verdict"] == "blocked" and res["tries"] == 2


def test_evaluation_passes_offline():
    rep = evaluate.run()
    assert rep["ok"], [r for r in rep["rows"] if not r["pass"]]
