import pytest
from fastapi.testclient import TestClient

from haulplan.app import create_app


@pytest.fixture
def client():
    with TestClient(create_app()) as c:
        yield c


def plan(client, choice="none"):
    return client.post("/api/plan", json={"choice": choice}).json()


def approval(view, choice=None):
    return {"choice": choice or view["choice"], "number": view["number"],
            "trucks": [{"truck": t["truck"], "places": t["places"]} for t in view["trucks"]]}


def test_health_and_page(client):
    assert client.get("/health").status_code == 200
    assert "Which cars leave the yard today" in client.get("/").text


def test_plan_then_open_every_truck_then_approve(client):
    view = plan(client)
    assert view["headline"].startswith("6 trucks take")
    for truck in view["trucks"]:
        load = client.post("/api/truck", json={"choice": "none", "truck": truck["truck"]}).json()
        assert len(load["places"]) == 9
        assert all(a["is"] <= a["limit"] for a in load["axles"])
    sheets = client.post("/api/approve", json=approval(view)).json()["sheets"]
    assert len(sheets) == len(view["trucks"])
    assert "at least two tiedowns" in sheets[0]["csv"]


def test_a_plan_changed_in_another_tab_cannot_be_approved(client):
    first = plan(client)
    plan(client, "pickup")
    refused = client.post("/api/approve", json=approval(first))
    assert refused.status_code == 409
    assert "another tab" in refused.json()["message"]


def test_the_refused_car_cannot_be_slipped_into_a_load(client):
    view = plan(client, "pickup")
    body = approval(view)
    # Put the car that was left behind back beside the electric pickup.
    left = view["answer"]["left"]
    four = next(t for t in body["trucks"] if t["truck"] == view["answer"]["truck"])
    free = next(str(n) for n in range(1, 10) if str(n) not in four["places"])
    four["places"][free] = left
    refused = client.post("/api/approve", json=body)
    assert refused.status_code == 422
    assert "Not approved." in refused.json()["message"]


def test_a_car_number_sent_by_hand(client):
    body = approval(plan(client))
    body["trucks"][0]["places"]["1"] = "Y-999"
    refused = client.post("/api/approve", json=body)
    assert refused.status_code == 422
    assert "no car Y-999" in refused.json()["message"]


def test_a_valid_load_that_was_not_on_the_screen(client):
    body = approval(plan(client))
    body["trucks"] = body["trucks"][:-1]
    assert client.post("/api/approve", json=body).status_code == 409


def test_no_plan_no_approval_and_reset_goes_back_to_the_start(client):
    view = plan(client)
    assert client.post("/api/reset").status_code == 200
    assert client.post("/api/approve", json=approval(view)).status_code == 409


def test_two_visitors_do_not_see_each_others_plan(client):
    with TestClient(client.app) as other:
        first = plan(client)
        plan(other, "van")
        assert client.post("/api/approve", json=approval(first)).status_code == 200


def test_unreadable_requests_get_a_plain_message(client):
    for path, body in (("/api/plan", {"choice": "boat"}), ("/api/truck", {"choice": "none", "truck": "x"}),
                       ("/api/approve", {"choice": "none"})):
        answer = client.post(path, json=body)
        assert answer.status_code == 422 and answer.json()["message"]
    assert client.post("/api/truck", json={"choice": "none", "truck": 7}).status_code == 404
