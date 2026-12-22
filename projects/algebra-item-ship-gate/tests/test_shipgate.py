from fastapi.testclient import TestClient

from shipgate import gate, learner, wording
from shipgate.api import app
from shipgate.items import SKILLS, generate, satisfies, verify


def test_verifier_substitutes_instead_of_trusting_the_key():
    assert satisfies("3x - 4 = 11", "5")
    assert satisfies("2(x + 3) = 10", "2")
    assert satisfies("-x + 2 = 4x - 8", "2")
    assert not satisfies("3x - 4 = 11", "7/3")


def test_v2_items_all_pass_and_v1_is_caught():
    assert all(not verify(generate("v2", s, n)) for s in SKILLS for n in range(200))
    assert any(verify(generate("v1", s, n)) for s in SKILLS for n in range(30))


def test_gate_holds_v1_and_ships_v2():
    for name, verdict in (("v1-templates", "HOLD"), ("v2-templates", "SHIP")):
        assert gate.decide(gate.run(name)["metrics"], gate.THRESHOLDS)["verdict"] == verdict


def test_model_wording_that_changes_numbers_is_rejected_and_holds_the_release():
    result = gate.run("v2-model-wording", complete=lambda eq: ("I bought 999 apples.", "test", 100))
    assert {s["source"] for s in result["samples"]} == {"fallback"}
    assert gate.decide(result["metrics"], gate.THRESHOLDS)["verdict"] == "HOLD"
    assert wording.check("Add 4 to 3 times a number to get 11.", "3x + 4 = 11") is None


def test_no_model_counts_against_reliability():
    assert gate.run("v2-model-wording", complete=lambda eq: None)["metrics"]["reliability"] == 0


def test_mobile_signals_improve_prediction_and_change_the_next_item():
    m = learner.models()
    assert m["with_mobile_signals"]["auc"] > m["skill_only"]["auc"] + 0.03
    calm = {"response_seconds": 8, "answer_changes": 0, "scroll_backs": 0, "hint_opened": 0}
    stuck = {"response_seconds": 28, "answer_changes": 3, "scroll_backs": 2, "hint_opened": 1}
    assert learner.recommend(1.0, calm)["next_skill"] != learner.recommend(1.0, stuck)["next_skill"]


def test_drift_alarms_only_on_a_shift():
    assert learner.drift(0)["status"] == "stable"
    assert learner.drift(9)["status"] == "alarm"


def test_api_guided_path():
    c = TestClient(app)
    assert c.get("/health").json() == {"status": "ok"}
    assert c.get("/").status_code == 200
    body = c.post("/api/benchmark", json={"candidate": "v1-templates"}).json()
    assert body["verdict"] == "HOLD" and body["failures"]
    assert c.post("/api/benchmark", json={"candidate": "nope"}).status_code == 404
    item = c.post("/api/next-item", json={}).json()
    assert item["verifier"] == ["passed"] and "key" not in item["item"]
    assert c.get("/api/drift", params={"latency_shift": 9}).json()["status"] == "alarm"
