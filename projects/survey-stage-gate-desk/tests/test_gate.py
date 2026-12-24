from fastapi.testclient import TestClient

from stagegate import gate
from stagegate.app import app

client = TestClient(app)


def test_recommendations_follow_the_evidence():
    got = {w["id"]: w["recommended"] for w in gate.portfolio()["workstreams"]}
    assert got == {"report": "go", "ask": "hold", "questionnaire": "stop", "fieldq": "go", "measure": "stop"}


def test_one_language_fails_the_translation_tool():
    q = gate.evaluate(gate.BY_ID["questionnaire"])
    assert [c["verdict"] for c in q["criteria"]] == ["met", "met", "missed"]


def test_moving_a_threshold_after_results_does_not_change_the_verdict():
    q = gate.evaluate(gate.BY_ID["questionnaire"], {"Hausa": 0.6})
    hausa = q["criteria"][2]
    assert hausa["verdict"] == "missed" and hausa["trial"]["verdict"] == "met"
    assert q["recommended"] == "stop"


def test_stop_moves_only_unspent_money_and_total_is_unchanged():
    out = gate.review({"measure": {"call": "stop", "to": "report"}})
    assert out["moves"] == [{"from": "measure", "to": "report", "amount": 390_000}]
    assert out["money"]["measure"] == 310_000 and out["money"]["report"] == 1_030_000
    assert out["total"] == sum(w["budget"] for w in gate.WORKSTREAMS)
    assert "## Stopped: New measurement" in out["report"]


def test_going_against_the_evidence_needs_a_reason():
    r = client.post("/api/review", json={"decisions": {"measure": {"call": "go"}}})
    assert r.status_code == 422 and "evidence says stop" in r.json()["detail"]
    ok = {"call": "go", "reason": "Ministry asked to extend the pilot one round."}
    r = client.post("/api/review", json={"decisions": {"measure": ok}})
    assert r.status_code == 200 and ok["reason"] in r.json()["report"]


def test_money_cannot_move_to_a_stopped_workstream():
    r = client.post(
        "/api/review",
        json={"decisions": {"measure": {"call": "stop", "to": "questionnaire"}, "questionnaire": {"call": "stop", "to": "report"}}},
    )
    assert r.status_code == 422


def test_pages_answer():
    assert client.get("/health").json() == {"status": "ok"}
    assert "Stage-gate review" in client.get("/").text
    assert client.post("/api/trial", json={"workstream": "nope", "targets": {}}).status_code == 422
