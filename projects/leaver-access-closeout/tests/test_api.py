import pytest
from fastapi.testclient import TestClient

from closeout import api
from closeout.api import app


@pytest.fixture
def client() -> TestClient:
    c = TestClient(app)
    c.post("/api/reset")
    return c


def test_health_and_first_screen(client):
    assert client.get("/health").status_code == 200
    page = client.get("/")
    assert page.status_code == 200 and "Run offboarding" in page.text
    assert client.get("/api/case").json()["ways_in"] > 0


def test_timeout_answers_424_then_recovers(client):
    assert client.post("/api/accounts/cloud/remove").status_code == 424
    assert client.post("/api/accounts/cloud/remove").status_code == 200


def test_guided_path(client):
    assert client.post("/api/run").status_code == 200
    assert client.post("/api/close").status_code == 409
    assert client.post("/api/accounts/social/transfer", json={"new_owner": "E-1007"}).status_code == 200
    assert client.post("/api/accounts/cloud/remove").status_code == 200
    assert client.post("/api/secrets/rotate").status_code == 200
    done = client.post("/api/close").json()
    assert done["closed"] and done["ways_in"] == 0
    csv = client.get("/api/evidence.csv")
    assert "verified removed" in csv.text and "attachment" in csv.headers["content-disposition"]


def test_bad_input(client):
    assert client.post("/api/accounts/nope/remove").status_code == 404
    assert client.post("/api/accounts/chat/transfer", json={"new_owner": "E-1007"}).status_code == 409
    assert client.post("/api/device/receive", json={"asset_tag": "x" * 99}).status_code == 422


def test_reset_restores_the_sample(client):
    before = client.get("/api/case").json()["ways_in"]
    client.post("/api/run")
    client.post("/api/reset")
    assert client.get("/api/case").json()["ways_in"] == before


def test_two_visitors_do_not_touch_each_others_ticket(client):
    other = TestClient(app)
    other.get("/api/case")
    client.post("/api/run")
    assert client.get("/api/case").json()["open_accounts"] == 2
    assert other.get("/api/case").json()["open_accounts"] == 7


def test_after_a_restart_the_visitor_is_told_and_can_go_on(client):
    client.post("/api/run")
    api.tickets.clear()
    lost = client.post("/api/secrets/rotate")
    assert lost.status_code == 409 and "started again" in lost.json()["detail"]
    client.get("/api/case")  # the page loads the ticket again after each refusal
    assert client.post("/api/run").status_code == 200


def test_a_browser_without_cookies_is_told_why_nothing_is_kept():
    refused = TestClient(app).post("/api/run")
    assert refused.status_code == 409 and "cookie" in refused.json()["detail"]


def test_number_of_kept_tickets_is_bounded():
    for _ in range(api.MAX_TICKETS + 5):
        TestClient(app).get("/api/case")
    assert len(api.tickets) == api.MAX_TICKETS
