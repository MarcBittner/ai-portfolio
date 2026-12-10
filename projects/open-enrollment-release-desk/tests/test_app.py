from fastapi.testclient import TestClient

from enrollment_desk import domain, evaluate, kit
from enrollment_desk.api import app

client = TestClient(app)


def test_health_and_meta():
    assert client.get("/health").json()["ok"] is True
    m = client.get("/api/meta").json()
    assert m["scenarios"] and m["fields"] and m["risky"]


def test_every_scenario_analyses_and_rule_planner_passes():
    for sc in domain.SCENARIOS:
        inp = domain.normalize(sc["inp"])
        assert domain.analyze(inp)["metrics"]
        res = kit.judge(inp, domain.rule_proposal(inp))
        assert res["verdict"] == "passed", (sc["label"], res["checks"])
        assert res["after"]["ok"]


def test_first_scenario_is_flagged_and_risky_change_is_blocked():
    inp = domain.normalize(domain.SCENARIOS[0]["inp"])
    assert domain.analyze(inp)["ok"] is False
    res = kit.judge(inp, domain.parse(domain.RISKY, inp, strict=False))
    assert res["verdict"] == "blocked"


def test_blocked_change_cannot_be_approved_and_passing_one_can():
    inp = domain.SCENARIOS[0]["inp"]
    bad = client.post("/api/check", json={"inp": inp, "proposal": domain.RISKY}).json()
    assert client.post(f"/api/approve/{bad['id']}").status_code == 409
    good = client.post("/api/propose", json={"inp": inp, "use_model": False}).json()
    assert good["source"] == "rules" and good["verdict"] == "passed"
    out = client.post(f"/api/approve/{good['id']}").json()
    assert out["artifact"] and out["audit"][-1]["id"] == good["id"]


def test_bad_input_is_422():
    assert client.post("/api/analyze", json={"inp": {"nope": 1}}).status_code == 422


def test_model_unreachable_falls_back_to_rules(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("LLM_TIMEOUT", "1")
    res = kit.propose(domain.normalize(domain.SCENARIOS[0]["inp"]), True)
    assert res["source"] == "rules" and "rule planner" in res["note"]


def test_model_answer_is_validated(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    import json
    inp = domain.normalize(domain.SCENARIOS[0]["inp"])
    monkeypatch.setattr(kit, "chat", lambda *a, **k: {"text": json.dumps(domain.RISKY), "tier": "t", "label": "fake"})
    res = kit.propose(inp, True)
    assert res["source"] == "model" and res["verdict"] == "blocked" and res["tries"] == 2


def test_evaluation_passes_offline():
    rep = evaluate.run()
    assert rep["ok"], [r for r in rep["rows"] if not r["pass"]]


def test_pen_test_scenario_defers_only_the_migration():
    assert domain.rule_proposal(domain.normalize(domain.SCENARIOS[0]["inp"]))["defer"] == ["migration"]


def test_failing_assistant_is_held_back():
    inp = domain.normalize(domain.SCENARIOS[1]["inp"])
    p = domain.rule_proposal(inp)
    assert "assistant" in p["defer"]
    assert "AI broker assistant" in domain.render(inp, p).split("Moves to after open enrollment:")[1]
