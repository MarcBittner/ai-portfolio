from fastapi.testclient import TestClient

from paydesk import core
from paydesk.api import app

client = TestClient(app)


def waves(result):
    return {r["id"]: r["wave"] for r in result["ideas"]}


def test_plan_keeps_capacity_and_entry_rules():
    result = client.post("/api/plan", json={"ideas": core.IDEAS}).json()
    assert all(u <= result["settings"]["points_per_wave"] for u in result["used"])
    for r in result["ideas"]:
        if r["wave"] and (r["coverage"] or r["data"] <= 2):
            assert r["wave"] >= 2, r["id"]
    assert result["total"]["yearly"] == sum(r["yearly"] for r in result["ideas"] if r["wave"])
    assert "Wave 1" in result["readout"]


def test_room_to_spare_still_keeps_coverage_work_out_of_wave_one():
    got = waves(core.plan(core.IDEAS, {"points_per_wave": 200}))
    assert got["pa-review"] == got["claim-appeal"] == 2
    assert got["care-summary"] == 2
    assert got["pa-intake"] == 1


def test_value_arithmetic():
    r = core.score(core.IDEAS[0], core.DEFAULTS)
    assert r["hours"] == 868
    assert r["yearly"] == 12 * (868 * 48 - 6200 * 0.12)


def test_less_capacity_leaves_ideas_out():
    small = core.plan(core.IDEAS, {"points_per_wave": 8})
    assert any(w is None for w in waves(small).values())
    assert waves(small)["pa-review"] is None


def test_coverage_work_always_keeps_a_clinician():
    for idea in core.IDEAS:
        assert ("Clinician decides" in [c["name"] for c in core.controls(idea)]) == idea["coverage"]


def test_pilot_verdicts():
    good = dict(coverage=True, cases=400, correct=396, overridden=20, minutes_before=30, minutes_after=18, unsafe=0)
    assert client.post("/api/pilot", json=good).json()["verdict"] == "Go"
    assert client.post("/api/pilot", json={**good, "correct": 385}).json()["verdict"] == "Hold"
    assert client.post("/api/pilot", json={**good, "unsafe": 1}).json()["verdict"] == "Stop"
    assert client.post("/api/pilot", json={**good, "correct": 401}).status_code == 422
