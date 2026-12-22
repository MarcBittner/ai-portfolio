import pytest
from fastapi.testclient import TestClient

from trailrecs.app import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def fresh(client):
    client.post("/api/reset")


def post(client, path, **body):
    r = client.post(f"/api/{path}", json=body or None)
    assert r.status_code == 200, r.text
    return r.json()


def candidate(client, data):
    post(client, "train", data=data)
    return post(client, "evaluate")["evaluation"]


def status(state, request):
    return next(i for i in state["plan"]["items"] if i["id"] == request)["status"]


def test_autumn_is_healthy_and_every_dbt_test_passes(client):
    s = client.get("/api/state").json()
    assert s["run"]["ok"] and s["run"]["tests_passed"] == s["run"]["tests_total"] > 0
    assert not s["monitor"]["drifted"]


def test_first_snow_drifts_and_drops_the_hit_rate(client):
    s = post(client, "load-week")
    assert s["monitor"]["needs_release"]
    assert s["monitor"]["latest"]["feature"] == "above_snow_kft"
    assert s["monitor"]["latest"]["hit_rate"] < s["monitor"]["baseline"] - 0.2
    assert any(t["snowed_in"] for t in s["top"]["North Range"])


def test_gate_blocks_an_autumn_only_candidate_and_passes_one_that_saw_snow(client):
    post(client, "load-week")
    assert not candidate(client, "base")["pass"]
    assert client.post("/api/promote").status_code == 409
    assert candidate(client, "new_weeks")["pass"]


def test_promote_then_roll_back(client):
    post(client, "load-week")
    candidate(client, "all")
    s = post(client, "promote")
    assert s["production"] == 2 and not s["monitor"]["needs_release"]
    assert not any(t["snowed_in"] for t in s["top"]["North Range"])
    s = post(client, "rollback")
    assert s["production"] == 1 and s["monitor"]["needs_release"]


def test_kilometre_week_is_held_until_converted(client):
    post(client, "load-week")
    s = post(client, "load-week")
    assert s["held"]["week"] == "Nov 9" and s["week"] == "Nov 2"
    assert s["held"]["failed"][0]["rows"] == 5400
    assert client.post("/api/load-week").status_code == 409
    s = post(client, "convert")
    assert s["week"] == "Nov 9" and s["held"] is None and s["run"]["ok"]


def test_incident_takes_capacity_and_the_update_says_what_slips(client):
    calm = client.get("/api/state").json()
    assert status(calm, "similar") == "This sprint"
    s = post(client, "load-week")
    assert status(s, "snow") == "This sprint"
    assert status(s, "similar") == "Slips to next sprint"
    assert "Slipping:" in s["plan"]["update"]


def test_member_location_work_waits_for_privacy_review(client):
    assert status(client.get("/api/state").json(), "heat") == "Waiting for privacy review"
    assert status(post(client, "requests/heat/privacy-review"), "heat") != "Waiting for privacy review"


def test_moving_a_request_up_changes_what_slips(client):
    post(client, "load-week")
    for _ in range(4):
        s = post(client, "requests/similar/up")
    assert status(s, "similar") == "This sprint"
    assert status(s, "churn") == "Slips to next sprint"
