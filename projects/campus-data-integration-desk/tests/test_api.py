import pytest
from fastapi.testclient import TestClient

from campusdesk import db
from campusdesk.api import app

client = TestClient(app)
BASE = "/api/campuses/northfield"


@pytest.fixture(autouse=True)
def fresh():
    db.reset()


def failed(d):
    return [c["check"] for c in d["result"]["checks"] if not c["ok"]]


def test_blocked_campus_goes_live_after_mapping_and_crosswalk_fixes():
    d = client.post(f"{BASE}/load").json()
    assert d["status"] == "Blocked"
    assert "Every required field is mapped" in failed(d)
    assert "Enrollments: rejects at or under 2%" in failed(d)
    assert client.post(f"{BASE}/go-live").status_code == 409

    client.put(f"{BASE}/field-map", json={"field": "gpa", "source_column": "CUM_GPA_4PT"})
    client.put(f"{BASE}/term-map", json={"source_code": "202680", "term": "2026FA"})
    assert client.post(f"{BASE}/go-live").status_code == 409

    d = client.post(f"{BASE}/load").json()
    assert d["status"] == "Ready for go-live", failed(d)
    assert d["reject_total"] > 0
    assert client.post(f"{BASE}/go-live").json()["status"] == "Live"


def test_reloading_publishes_the_same_rows():
    first = client.post(f"{BASE}/load").json()["result"]
    assert client.post(f"{BASE}/load").json()["result"] == first


def test_reassigning_a_campus_clears_the_overloaded_engineer():
    p = client.get("/api/portfolio").json()
    assert {c["key"]: c["status"] for c in p["campuses"]} == {
        "harbor": "Blocked", "northfield": "Not loaded", "ridgeline": "Ready for go-live"}
    assert [t["name"] for t in p["team"] if t["due"] > t["available"]] == ["Marcus T."]
    client.put("/api/campuses/harbor/engineer", json={"engineer": "Lena O."})
    team = client.get("/api/portfolio").json()["team"]
    assert not [t for t in team if t["due"] > t["available"]]


def test_status_note_and_rejects_file():
    assert "Blocking:" in client.get("/api/campuses/harbor/status-note").text
    assert client.get("/api/campuses/harbor/rejects.csv").text.startswith("dataset,line,student_id,reason")
    assert client.get("/api/campuses/nowhere").status_code == 404
