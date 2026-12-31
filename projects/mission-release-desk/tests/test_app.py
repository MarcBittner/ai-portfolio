import pytest
from fastapi.testclient import TestClient

from app import rules
from app.main import app

client = TestClient(app)
CLEAR = [{"x": 2.5, "y": 4, "alt": 150}, {"x": 3.2, "y": 5.2, "alt": 180}, {"x": 2, "y": 5.6, "alt": 160}]
FLAWED = [{"x": 3, "y": 7, "alt": 120}, {"x": 7, "y": 6.4, "alt": 150}, {"x": 5.3, "y": 3, "alt": 150}]


def failed(aircraft, points):
    return {c["key"] for c in rules.check(aircraft, points)["checks"] if not c["ok"]}


@pytest.fixture
def desk():
    return client.post("/api/desks").json()["id"]


def save(desk, points, aircraft="KT-1"):
    return client.put(f"/api/desks/{desk}/plan", json={"aircraft": aircraft, "waypoints": points})


def act(desk, action, role, reason=""):
    return client.post(f"/api/desks/{desk}/act", json={"action": action, "role": role, "reason": reason})


def test_checks_name_each_fault():
    assert failed("KT-1", CLEAR) == set()
    assert failed("KT-1", FLAWED) == {"area", "terrain"}
    assert failed("KT-3", CLEAR) == {"firmware"}
    assert failed("KT-1", [{"x": 9.5, "y": 9.5, "alt": 350}]) >= {"link", "ceiling"}
    assert "battery" in failed("KT-2", [{"x": 1, "y": 9, "alt": 250}, {"x": 8, "y": 9, "alt": 250}])


def test_low_legs_say_where_they_are():
    terrain = next(c for c in rules.check("KT-1", FLAWED)["checks"] if c["key"] == "terrain")
    assert "launch to point 1 (50 m inside the hill)" in str(terrain)
    low = [{"x": 2.5, "y": 4, "alt": 40}]
    terrain = next(c for c in rules.check("KT-1", low)["checks"] if c["key"] == "terrain")
    assert "(40 m above ground)" in str(terrain)


def test_release_needs_both_roles(desk):
    save(desk, CLEAR)
    assert act(desk, "release", "operator").status_code == 409
    assert act(desk, "submit", "operator").status_code == 200
    assert act(desk, "approve", "operator").status_code == 403
    assert act(desk, "approve", "lead").status_code == 200
    assert act(desk, "release", "operator").json()["status"] == "released"


def test_failed_checks_block_submission(desk):
    save(desk, FLAWED)
    answer = act(desk, "submit", "operator")
    assert answer.status_code == 409 and "restricted area" in answer.json()["detail"]


def test_an_edit_voids_the_approval(desk):
    save(desk, CLEAR)
    act(desk, "submit", "operator")
    act(desk, "approve", "lead")
    changed = save(desk, CLEAR[:2]).json()
    assert changed["status"] == "draft"
    assert act(desk, "release", "operator").status_code == 409


def test_return_needs_a_reason(desk):
    save(desk, CLEAR)
    act(desk, "submit", "operator")
    assert act(desk, "return", "lead", "  ").status_code == 422
    assert act(desk, "return", "lead", "Fly higher").json()["status"] == "draft"


def test_bad_input_and_unknown_desk(desk):
    assert save(desk, [{"x": 99, "y": 1, "alt": 100}]).status_code == 422
    assert save(desk, CLEAR, "XX").status_code == 422
    assert save("nope", CLEAR).status_code == 404
    assert client.get("/").status_code == 200
