from fastapi.testclient import TestClient

from hands import engine
from hands.api import app

client = TestClient(app)
PSU = {"kind": "replace", "asset": "gw-01", "part": "PSU", "start": "18:00"}
GOOD = {"rack": "H-R12", "u": 10, "serial_in": "PSU-88121", "light": "green", "photos": 3}


def blocked(job):
    return [c["name"] for c in engine.plan(job)["checks"] if not c["ok"]]


def test_closes_only_when_the_report_matches():
    assert client.post("/api/close", json={"job": PSU, "report": GOOD}).json()["closed"] is True
    wrong = client.post("/api/close", json={"job": PSU, "report": {**GOOD, "serial_in": "PSU-88122"}}).json()
    assert wrong["closed"] is False and "PSU-88121" in wrong["reply"]
    assert client.post("/api/close", json={"job": PSU, "report": {**GOOD, "photos": 2}}).json()["closed"] is False


def test_power_must_hold_with_one_feed_lost():
    job = {"kind": "install", "model": "gpu-4u", "rack": "H-R14", "u": 20, "start": "18:00"}
    assert blocked(job) == ["Power with one feed lost"]
    assert engine.plan(job)["steps"] == []
    assert blocked({**job, "rack": "N-R03"}) == []


def test_space_spares_live_work_and_trading_hours():
    assert blocked({"kind": "install", "model": "std-2u", "rack": "H-R12", "u": 19, "start": "18:00"}) == ["Rack space"]
    assert blocked({"kind": "replace", "asset": "gw-11", "part": "NIC", "start": "12:00"}) == ["Safe for the live role", "Outside trading hours"]
    assert blocked({"kind": "replace", "asset": "gw-11", "part": "PSU", "start": "18:00"}) == ["Spare on site"]
    assert blocked({"kind": "remove", "asset": "md-01", "start": "18:00"}) == ["Carries no live work"]
    assert blocked({**PSU, "start": "07:30"}) == ["Outside trading hours"]
    assert blocked({**PSU, "start": "23:30"}) == []


def test_wrong_input_names_the_field():
    r = client.post("/api/plan", json={**PSU, "start": "soon"})
    assert r.status_code == 422 and r.json()["detail"].startswith("start:")
    assert client.post("/api/plan", json={**PSU, "asset": "nope"}).json()["detail"].startswith("asset:")


def test_scorecard_follows_the_agreed_time():
    by = {p["provider"]: p for p in client.get("/api/providers?sla=30").json()["providers"]}
    assert by["Bluewire Hands"]["escalate"] is True and by["Northgate Onsite"]["escalate"] is False
    assert all(not p["escalate"] for p in client.get("/api/providers?sla=60").json()["providers"])
