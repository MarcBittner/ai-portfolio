from fastapi.testclient import TestClient

from pet_lab import engine
from pet_lab.api import app

c = TestClient(app)


def test_assignment_is_stable_and_splits_roughly_evenly():
    assert engine.bucket("u1", "reminder-tone") == engine.bucket("u1", "reminder-tone")
    n = sum(engine.bucket(f"u{i}", "reminder-tone") == "treatment" for i in range(2000))
    assert 900 < n < 1100


def test_assignment_differs_between_experiments():
    a = [engine.bucket(f"u{i}", "reminder-tone") for i in range(200)]
    b = [engine.bucket(f"u{i}", "quest-count") for i in range(200)]
    assert a != b


def test_underpowered_test_keeps_running_and_large_one_ships():
    small = engine.readout("reminder-tone", 500)
    assert small["decision"] == "Keep running"
    big = engine.readout("reminder-tone", 20000)
    assert big["decision"] == "Ship"


def test_guardrail_harm_stops_even_with_a_lift():
    r = engine.readout("quest-count", 20000)
    assert r["guardrail_worse"] and r["decision"] == "Stop"


def test_open_checklist_holds_and_flat_test_is_dropped():
    r = engine.readout("mood-card", 20000)
    assert r["decision"] == "Hold" and not engine.checklist("mood-card")["ready"]
    assert engine.readout("breathing-first", 20000)["decision"] == "Drop"


def test_events_are_idempotent():
    body = {"event_id": "e1", "user": "tester", "quest": "breathing"}
    first = c.post("/api/v1/events", json=body).json()
    again = c.post("/api/v1/events", json=body).json()
    assert not first["duplicate"] and again["duplicate"]
    assert first["pet"]["energy"] == again["pet"]["energy"] == 35


def test_validation_and_unknowns():
    assert c.post("/api/v1/events", json={"event_id": "x", "user": "u", "quest": "nap"}).status_code == 422
    assert c.get("/api/v1/experiments/nope").status_code == 404
    assert c.get("/api/v1/experiments?n_per_arm=5").status_code == 422


def test_ideas_ranked_by_score():
    s = [i["score"] for i in engine.ranked_ideas()]
    assert s == sorted(s, reverse=True) and engine.ranked_ideas()[0]["id"] == "I4"
