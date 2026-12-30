from fastapi.testclient import TestClient

from skillgate.api import TOUR_PATH, app

client = TestClient(app)


def evaluate(training, model, collected, bar=85):
    res = client.post("/api/evaluate", json={"training": training, "model": model, "collected": collected, "bar": bar})
    assert res.status_code == 200
    return res.json()


def test_a_skill_perfect_in_simulation_is_held():
    r = evaluate("nominal", "full", [])
    assert r["sim_rate"] == 100 and r["floor_rate"] < 50 and not r["ship"]
    assert all(row["low"] >= 0 for row in r["rows"])


def test_data_on_the_two_weakest_conditions_turns_hold_into_ship():
    held = evaluate(*TOUR_PATH[2])
    assert not held["ship"] and held["weakest"] == "heavy"
    one = evaluate(*TOUR_PATH[3])
    assert not one["ship"] and one["weakest"] == "stiff"
    done = evaluate(*TOUR_PATH[4])
    assert done["ship"] and done["reasons"] == [] and all(r["passed"] for r in done["rows"])
    assert done["spend"]["dollars"] > one["spend"]["dollars"] > held["spend"]["dollars"]


def test_a_late_model_is_never_shipped():
    r = evaluate("randomized", "full", ["heavy", "stiff", "light", "busy", "standard"], 80)
    assert not r["ship"] and any("latency" in x for x in r["reasons"])


def test_own_tote_and_bad_input():
    body = {"training": "randomized", "model": "compressed", "collected": ["heavy", "stiff"], "mass": 11, "friction": 10, "extra_delay": 0}
    r = client.post("/api/trial", json=body).json()
    assert r["placed"] and r["path"]
    assert client.post("/api/trial", json={**body, "mass": 500}).status_code == 422
    assert client.post("/api/evaluate", json={"collected": ["moon"]}).status_code == 422
