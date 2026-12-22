from fastapi.testclient import TestClient

from roadgate import data, model
from roadgate.app import app

client = TestClient(app)


def test_intake_rejects_each_planted_fault():
    body = client.get("/api/intake").json()
    assert body["received"] - body["accepted"] == len(body["rejected"]) == 13
    reasons = {r["reason"] for r in body["rejected"]}
    assert "duplicate section id" in reasons and "district not in county list" in reasons
    clean, _ = data.ingest(data.raw_batch())
    assert clean.section_id.is_unique and clean.rut_mm.between(0, 60).all()


def test_default_targets_release_a_model_and_not_the_old_rule():
    body = client.post("/api/evaluate", json={}).json()
    results = {m["key"]: m for m in body["models"]}
    assert body["chosen"] in ("logistic", "boosting")
    assert not results["rule"]["passes"]
    assert results[body["chosen"]]["passes"]


def test_impossible_targets_hold_release_and_block_monitoring():
    goals = {"capacity": 10}
    assert client.post("/api/evaluate", json=goals).json()["chosen"] is None
    assert client.post("/api/monitor", json={"goals": goals}).status_code == 409
    assert "do not release" in client.post("/api/brief", json=goals).text


def test_new_camera_raises_a_hold_for_west_only():
    steady = client.post("/api/monitor", json={"scenario": "same_equipment"}).json()
    changed = client.post("/api/monitor", json={"scenario": "new_camera"}).json()
    assert not steady["hold"]
    assert changed["hold"] and "West" in changed["action"]
    assert {r["district"] for r in changed["drift"] if r["alert"]} == {"West"}
    assert changed["metrics"]["district_recall"]["West"] < steady["metrics"]["district_recall"]["West"]


def test_threshold_keeps_the_required_recall():
    frame = model.prepared()["split"]["tune"]
    p = model.probabilities("logistic", frame)
    cut = model.threshold_for(p, frame.failing.to_numpy(), 0.9)
    assert model.measure(frame, p, cut)["recall"] >= 0.9


def test_bad_goal_is_refused():
    assert client.post("/api/evaluate", json={"min_recall": 2}).status_code == 422
