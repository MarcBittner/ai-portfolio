from fastapi.testclient import TestClient

from clockdesk import engine
from clockdesk.api import app

client = TestClient(app)


def replay(**changes):
    settings = {k: dict(v) for k, v in engine.INHERITED.items()}
    settings.update(changes)
    r = client.post("/api/run", json={"settings": settings, "ack": 25, "target": 15})
    assert r.status_code == 200
    return r.json()


def rule(threshold, mode, option):
    return {"threshold": threshold, "mode": mode, "option": option}


def test_cut_off_stops_the_reads_and_blocks_the_approved_engineer():
    d = replay(cross=rule(50, "auto", False))
    token = next(a for a in d["attacks"] if a["name"] == "Stolen integration token")
    assert token["contained_after"] == 1
    assert token["records_reached"] == 80
    assert d["totals"]["legit_cut_off"] == 1


def test_trusting_the_ticket_keeps_the_speed_without_the_wrong_cut_off():
    d = replay(cross=rule(50, "auto", True))
    assert d["totals"]["legit_cut_off"] == 0
    assert next(a for a in d["attacks"] if a["rule"] == "cross")["records_reached"] == 80


def test_best_policy_contains_all_three_in_target_and_stops_nobody_real():
    r = client.post("/api/best", json={"ack": 25})
    d = replay(**r.json()["settings"])
    assert d["totals"]["in_target"] == 3
    assert d["totals"]["legit_cut_off"] == 0


def test_wrong_input_names_the_field():
    r = client.post("/api/run", json={"settings": engine.INHERITED, "ack": 0, "target": 15})
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"][-1] == "ack"
