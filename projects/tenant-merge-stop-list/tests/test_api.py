import pytest
from fastapi.testclient import TestClient

from tenantstops.api import app

client = TestClient(app)


def show(first):
    return client.get("/api/show", params={"first": first}).json()


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Five Azure accounts become one" in client.get("/").text


def test_reports_first_is_refused_and_cannot_be_approved():
    out = show("reports")
    assert out["refusal"].startswith("Not on January 23")
    assert out["order"][0] == {"name": "Reports", "date": "February 6"}
    answer = client.post("/api/approve", json={"first": "reports", "fingerprint": out["fingerprint"]})
    assert answer.status_code == 422


def test_an_old_list_gets_409_and_the_new_one():
    old = show("payments")["fingerprint"]
    answer = client.post("/api/approve", json={"first": "stafftools", "fingerprint": old})
    assert answer.status_code == 409
    assert answer.json()["result"]["first"] == "stafftools"
    fresh = answer.json()["result"]["fingerprint"]
    assert client.post("/api/approve", json={"first": "stafftools", "fingerprint": fresh}).status_code == 200


def test_the_choice_is_a_real_one():
    start, other = show("stafftools"), show("payments")
    assert len(other["stops"]) > len(start["stops"])
    assert other["compare"].startswith(f"Before: {len(start['stops'])} stop")
    assert len(start["order"]) == 5


def test_the_unlisted_server_is_on_top():
    assert show("stafftools")["stops"][0]["unlisted"]


@pytest.mark.parametrize("bad", ["main", "nothing", "x" * 500])
def test_only_the_five_accounts_can_be_chosen(bad):
    assert client.get("/api/show", params={"first": bad}).status_code == 422
