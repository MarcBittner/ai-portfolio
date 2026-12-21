import pytest
from fastapi.testclient import TestClient

from squadboard import api
from squadboard.board import Board, RuleError

c = TestClient(api.app)


@pytest.fixture(autouse=True)
def fresh():
    c.post("/api/reset")


def test_removal_blocked_by_dependents():
    b = Board()
    with pytest.raises(RuleError) as e:
        b.move(3, "doing")
    assert "Reminder digest email" in e.value.blockers


def test_removal_of_leaf_feature_ships_and_hides_it():
    b = Board()
    for col in ("doing", "review", "shipped"):
        b.move(2, col)
    assert not b.features["csv"].live


def test_dependents_removal_unblocks_parent():
    b = Board()
    b.features["digest"].live = False
    b.move(3, "doing")
    assert b.items[3].status == "doing"


def test_bug_needs_regression_test_before_review():
    b = Board()
    with pytest.raises(RuleError, match="regression test"):
        b.move(1, "review")
    b.add_test(1, "test_last_slot_race")
    b.move(1, "review")
    assert b.items[1].status == "review"


def test_cannot_skip_columns():
    b = Board()
    with pytest.raises(RuleError, match="one column at a time"):
        b.move(5, "shipped")


def test_shipping_bug_fix_adds_to_today_velocity_and_clears_bug():
    b = Board()
    before = b.history[-1]
    b.move(6, "shipped")
    assert b.features["waitlist"].open_bugs == 0
    assert b.history[-1] == before + 2


def test_forecast_uses_completed_days_only():
    v = Board().velocity()
    assert v["per_day"] == 5.8
    assert v["remaining"] == 23


def test_redesign_bumps_version():
    b = Board()
    b.add_test(4, "test_one_step_form")
    for col in ("doing", "review", "shipped"):
        b.move(4, col)
    assert b.features["donate"].version == 2


def test_api_conflict_returns_blockers():
    r = c.post("/api/items/3/move", json={"to": "doing"})
    assert r.status_code == 409
    assert r.json()["blockers"]


def test_api_add_item_and_health():
    assert c.get("/health").status_code == 200
    r = c.post("/api/items", json={"kind": "bug", "title": "Wrong timezone on tickets", "target": "calendar", "points": 2})
    assert r.status_code == 200
    assert len(r.json()["items"]) == 7
