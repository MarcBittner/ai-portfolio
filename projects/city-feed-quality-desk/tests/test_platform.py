import pytest
from fastapi.testclient import TestClient

from cityfeeds.app import app
from cityfeeds.platform import Platform


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def fresh(client):
    client.post("/api/reset")


def zone(state, name):
    return next(z for z in state["zones"] if z["zone"] == name)


def feed(state, key):
    return next(f for f in state["feeds"] if f["key"] == key)


def test_baseline_publishes_with_all_tests_passing(client):
    s = client.get("/api/state").json()
    assert s["run"]["ok"] and s["run"]["tests_passed"] == s["run"]["tests_total"] > 0
    assert zone(s, "Old Town")["action"] == "Crew assigned"
    assert s["quarantine"] == []


def test_bad_rows_are_quarantined_and_the_board_updates(client):
    s = client.post("/api/next-hour").json()
    assert zone(s, "Harbour East")["action"] == "Send a crew"
    assert sorted(q["reject_reason"] for q in s["quarantine"]) == [
        "date is not DD/MM/YYYY", "duplicate reading", "duplicate ticket",
        "pressure outside 0 to 200 psi", "zone not in asset register"]


def test_renamed_column_holds_the_batch_until_approved(client):
    client.post("/api/next-hour")
    s = client.post("/api/next-hour").json()
    held = feed(s, "pressure")
    assert held["held"]["new"] == ["pressure_kpa"] and not held["sla_met"]
    assert zone(s, "Westfield")["action"] == "Watch" and zone(s, "Westfield")["stale"]
    s = client.post("/api/approve-mapping").json()
    assert zone(s, "Westfield")["action"] == "Send a crew" and not zone(s, "Westfield")["stale"]
    assert zone(s, "Westfield")["avg_pressure_psi"] == pytest.approx(27.5, abs=0.1)
    assert feed(s, "pressure")["sla_met"]
    assert client.post("/api/approve-mapping").status_code == 409


def test_hours_held_without_approval_are_replayed(client):
    for _ in range(3):
        client.post("/api/next-hour")
    assert client.post("/api/next-hour").status_code == 409
    s = client.post("/api/approve-mapping").json()
    assert feed(s, "pressure")["last_accepted"] == "11:00"
    assert zone(s, "Old Town")["action"] == "Normal"


def test_identities_are_masked_by_role_and_every_view_is_logged(client):
    masked = client.get("/api/calls", params={"zone": "Old Town", "role": "Operations analyst"}).json()
    assert masked[0]["caller_name"] == "D. R." and masked[0]["caller_phone"] == "***-**42"
    full = client.get("/api/calls", params={"zone": "Old Town", "role": "Utility supervisor"}).json()
    assert full[0]["caller_name"] == "Dana Reyes"
    log = client.get("/api/audit").json()
    assert [a["identities"] for a in log] == ["shown", "masked"]
    assert client.get("/api/calls", params={"zone": "Old Town", "role": "root"}).status_code == 409


def test_lineage_reaches_the_raw_feeds(client):
    names = []

    def walk(n):
        names.append(n["name"])
        for p in n["from"]:
            walk(p)

    walk(client.get("/api/lineage").json()[0])
    assert {"zone_status", "stg_pressure", "checked_pressure", "bronze.pressure_readings"} <= set(names)


def test_failed_dbt_test_keeps_the_last_published_board():
    p = Platform()
    before = p.state()["zones"]
    p._sql("delete from bronze.pressure_readings where zone = 'Lakeside'")
    assert p.build() is False
    assert p.state()["zones"] == before
    assert any("avg_pressure_psi" in name for name in p.run["failed"])
    p.close()
