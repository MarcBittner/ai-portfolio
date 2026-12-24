import pytest
from fastapi.testclient import TestClient

from lakeops import access, gate
from lakeops.api import app
from lakeops.pipeline import FAULTS, Lake
from lakeops.plans import SAMPLES


def feed(lake, name="hospital_beds"):
    return next(f for f in lake.status() if f["feed"] == name)


@pytest.mark.parametrize("fault", ["throttled", "expired_secret", "bad_rows", "new_column"])
def test_pipeline_fixes_these_itself(fault):
    lake = Lake()
    [incident] = lake.run("hospital_beds", fault)
    assert incident["state"] == "fixed"
    assert feed(lake)["state"] == "current"


def test_bad_rows_are_quarantined_not_published():
    lake = Lake()
    lake.run("hospital_beds", "bad_rows")
    assert feed(lake)["quarantined"] == 3
    assert all(r["available_beds"] >= 0 for r in lake.feeds["hospital_beds"]["table"])


@pytest.mark.parametrize("name", ["hospital_beds", "shelter_census", "resource_requests", "incident_log"])
def test_rename_holds_until_a_person_approves(name):
    lake = Lake()
    before = list(lake.feeds[name]["table"])
    [incident] = lake.run(name, "renamed_column")
    assert incident["state"] == "needs a person"
    assert lake.feeds[name]["table"] == before and feed(lake, name)["state"] == "held"
    lake.run()
    assert lake.feeds[name]["table"] == before
    lake.approve_mapping(name)
    assert feed(lake, name)["state"] != "held" and incident["state"] == "closed by you"


def test_late_feed_goes_stale():
    lake = Lake()
    for _ in range(4):
        lake.run("incident_log", "late")
    assert feed(lake, "incident_log")["state"] == "stale"


def test_roles_and_cost():
    lake = Lake()
    engineer = access.query(lake, "data_engineer", "hospital_beds", [], False)
    assert engineer["withheld"] == ["contact_name", "contact_phone"]
    assert "contact_name" not in engineer["rows"][0]
    one = access.query(lake, "data_engineer", "hospital_beds", ["county"], True)
    assert one["scanned_gb"] < engineer["scanned_gb"]
    with pytest.raises(access.Denied):
        access.query(lake, "hospital_liaison", "incident_log", [], False)


def test_gate():
    rules = {f["rule"] for f in gate.check(SAMPLES["hand_written"]["plan"])}
    assert rules == {"s3-public-block", "s3-encryption", "lake-grant-too-wide", "iam-wildcard", "secret-rotation", "govcloud-partition"}
    assert gate.check(SAMPLES["module"]["plan"]) == []


def test_api_keeps_visitors_apart():
    c = TestClient(app)
    assert c.get("/health").status_code == 200
    assert "Emergency data lake desk" in c.get("/").text
    assert c.get("/api/meta").json()["module"]
    a, b = {"x-visitor": "a"}, {"x-visitor": "b"}
    for fault in FAULTS:
        assert c.post("/api/run", json={"feed": "shelter_census", "fault": fault}, headers=a).status_code == 200
    assert c.get("/api/state", headers=b).json()["incidents"] == []
    first = c.get("/api/state", headers=a).json()["incidents"][0]
    assert c.post("/api/explain", json={"id": first["id"]}, headers=a).json()["text"]
    assert c.post("/api/approve/incident_log", headers=a).status_code == 409
    assert "lake_freshness_minutes" in c.get("/metrics", headers=a).text
