import pytest
from fastapi.testclient import TestClient

from gapdesk import engine
from gapdesk.api import app
from gapdesk.data import ALERTS, BY_ID

client = TestClient(app)
ALL_FIXES = ["connect:idp", "connect:tickets", "connect:mail", "playbook:consent"]


@pytest.fixture(autouse=True)
def reset():
    client.post("/api/reset")


def test_truth_is_not_read_by_the_engine():
    for a in ALERTS:
        flipped = {**a, "truth": "benign" if a["truth"] == "malicious" else "malicious"}
        assert engine.investigate(flipped, ALL_FIXES) == engine.investigate(a, ALL_FIXES)


def test_unconnected_tool_is_never_read_as_clean():
    r = engine.investigate(BY_ID["ALR-03"])
    assert r["verdict"] == "needs analyst"
    assert "Identity provider" in r["missing"]
    assert engine.investigate(BY_ID["ALR-03"], {"connect:idp"})["verdict"] == "malicious"


def test_new_alert_class_needs_a_playbook():
    assert engine.investigate(BY_ID["ALR-19"])["steps"] == []
    assert engine.investigate(BY_ID["ALR-19"], {"playbook:consent", "connect:mail"})["verdict"] == "malicious"


def test_good_changes_fix_alerts_and_break_none():
    c = engine.compare(set(), set(ALL_FIXES))
    assert c["can_ship"] and c["candidate"]["correct"] > c["live"]["correct"]
    assert c["candidate"]["missed attack"] == 0


@pytest.mark.parametrize("rule", ["rule:ticket_closes", "rule:skip_memory"])
def test_speed_rules_that_miss_an_attack_are_blocked(rule):
    live = {"connect:tickets"}
    c = engine.compare(live, live | {rule})
    assert not c["can_ship"]
    assert any("ALR-11" in r for r in c["blocked_because"])


def test_ship_and_approve_through_the_api():
    assert client.post("/api/alerts/ALR-03/approve").status_code == 409
    assert client.post("/api/ship", json={"changes": ["connect:tickets", "rule:ticket_closes"]}).status_code == 409
    assert client.post("/api/ship", json={"changes": ALL_FIXES}).status_code == 200
    assert client.get("/api/alerts/ALR-03").json()["response"] == "Revoke sessions and reset the password"
    assert client.post("/api/alerts/ALR-03/approve").json() == {"approved": True}
    assert client.get("/api/overview").json()["totals"]["missed attack"] == 0


def test_bad_input():
    assert client.post("/api/replay", json={"changes": ["rule:delete_everything"]}).status_code == 422
    assert client.get("/api/alerts/ALR-99").status_code == 404
