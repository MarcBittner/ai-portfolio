from fastapi.testclient import TestClient

from amgate import data, model, pipeline
from amgate.api import app


def test_good_feedback_is_promoted_and_biased_logs_are_held():
    s = pipeline.Session()
    assert s.release("feedback_week", False)["promoted"]
    held = s.release("message_clicks", False)
    assert not held["promoted"] and s.serving["version"] == 2
    assert not next(c for c in held["gate"] if c["name"] == "no source gets worse")["ok"]


def test_leaked_and_tiny_batches_are_not_trained():
    for batch in ("test_leak", "tiny"):
        out = pipeline.Session().release(batch, False)
        assert out["trained"] is False and out["promoted"] is False


def test_new_wording_alarms_retraining_recovers_and_rollback_restores():
    s = pipeline.Session()
    s.release("feedback_week", True)
    before = s.week("later")
    assert before["alarm"]
    assert s.release("later_wording", False)["promoted"]
    assert s.week("later")["accuracy"] > before["accuracy"] + 0.3
    assert s.rollback()["ok"] and s.serving["version"] == 2


def test_shrinking_makes_the_model_smaller():
    weights, _ = model.train({}, data.launch_rows())
    assert model.size_kb(model.compress(weights), 8) < model.size_kb(weights, 64)


def test_api_main_action_and_input_errors():
    client = TestClient(app)
    head = {"x-session": "t1"}
    assert client.get("/health").json()["status"] == "ok"
    assert client.post("/api/release", json={"batch": "feedback_week"}, headers=head).json()["promoted"]
    assert client.get("/api/state", headers=head).json()["serving"] == 2
    assert client.post("/api/release", json={"batch": "nope"}, headers=head).status_code == 422
    assert client.post("/api/ask", json={"question": "x" * 121}, headers=head).status_code == 422
    assert len(client.post("/api/ask", json={"question": "when is the dentist"}, headers=head).json()["serving"]["top"]) == 3
    assert "Answer model release gate" in client.get("/").text
