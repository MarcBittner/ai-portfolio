import pytest
from fastapi.testclient import TestClient

from loginrules.app import app

client = TestClient(app)


def replay(rule="none"):
    r = client.get("/api/replay", params={"rule": rule})
    assert r.status_code == 200
    return r.json()


def test_the_evening_as_it_was():
    r = replay()
    assert (r["minutes_inside"], r["files"], r["ended"]) == ([195, 195], [64, 64], ["20:19", "20:19"])
    assert [p["minutes"] for p in r["parts"]] == [34, 24, 134, 3]
    assert [(c["result"], c["minutes"]) for c in r["clocks"]] == [("kept", 6), ("kept", 18), ("broken", 134)]
    assert r["fault"] == "partner" and r["case_log_alone"]["minutes"] == 3


def test_the_key_keeps_the_thief_out():
    r = replay("key")
    assert (r["verdict"], r["minutes_inside"], r["files"]) == ("prevented", [0, 0], [0, 0])
    assert "never gets in" in r["answer"][0]


def test_the_risk_rule_closes_mail_in_a_range_and_files_at_the_token_renewal():
    r = replay("risk")
    assert r["verdict"] == "cut" and r["mail_closed"] == ["17:31", "17:46"]
    assert r["ended"] == ["18:04", "18:04"] and r["minutes_inside"] == [60, 60]
    assert 0 < r["files"][0] < r["files"][1] < 64
    assert any(e["after"] for e in r["events"])


@pytest.mark.parametrize("rule", ["bind", "seal"])
def test_rules_that_do_nothing_here(rule):
    r = replay(rule)
    assert (r["verdict"], r["minutes_inside"], r["files"]) == ("nothing", [195, 195], [64, 64])


def test_no_rule_changes_what_the_partner_did():
    base = replay()["clocks"]
    for rule in ("key", "risk", "bind", "seal"):
        assert replay(rule)["clocks"] == base


def test_emergency_account_test_is_overdue():
    assert replay("seal")["emergency_test"] == {"days_ago": 131, "limit": 90}


def test_count_over_the_practice_incidents_and_both_kinds_of_mistake():
    p = replay("key")["practice"]
    assert sum(p["counts"].values()) == 24 and len(p["list"]) == 24
    assert p["said_stop_would_not"] == 0 and p["said_not_would"] == 0


def test_bad_input_and_downloads():
    assert client.get("/api/replay", params={"rule": "x"}).status_code == 422
    assert client.get("/health").status_code == 200
    assert client.get("/api/policies/risk.json").json()["conditions"]["userRiskLevels"] == ["high"]
    assert client.get("/api/policies/..%2F..%2Fduty.json").status_code == 404
    assert "Which rule would have stopped" in client.get("/").text
