from fastapi.testclient import TestClient

from lcvd import domain, evaluate, kit
from lcvd.api import app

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


def test_unsupported_diagnosis_and_missing_authorization_need_a_person():
    base = domain.normalize(domain.SCENARIOS[1]["inp"])
    assert domain.needs_person(base) == ["diagnosis E11.9 does not support 81528"]
    fixed = kit.judge(base, domain.rule_proposal(base))
    assert fixed["proposal"]["human_review"] == 1.0 and fixed["proposal"]["auto_submit"] == 0.0
    panel = domain.normalize(domain.SCENARIOS[0]["inp"])
    assert any("prior authorization" in x["text"] for x in domain.analyze(panel)["findings"])


def test_duplicate_line_is_withheld_not_resubmitted():
    inp = domain.normalize(domain.SCENARIOS[3]["inp"])
    prop = domain.rule_proposal(inp)
    assert prop["units"] == 0 and prop["billed"] == 0
    assert kit.judge(inp, prop)["verdict"] == "passed"
