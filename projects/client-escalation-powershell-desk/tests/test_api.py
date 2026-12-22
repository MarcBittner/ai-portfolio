import uuid

import pytest
from fastapi.testclient import TestClient

from escalation_desk.app import TICKETS, app

client = TestClient(app)


@pytest.fixture
def session():
    return {"X-Session": uuid.uuid4().hex}


def post(path, session, **body):
    return client.post(path, headers=session, json=body)


@pytest.mark.parametrize("ticket", sorted(TICKETS))
def test_checks_fail_then_pass_after_the_change(ticket, session):
    before = post(f"/api/tickets/{ticket}/check", session).json()
    assert before["status"] == "diagnosed"
    assert any(not f["ok"] for f in before["before"])
    after = post(f"/api/tickets/{ticket}/apply", session, client_approved=True).json()
    assert after["status"] == "verified", after["after"]
    closed = post(f"/api/tickets/{ticket}/close", session, root_cause="A cause long enough to record.").json()
    assert closed["status"] == "closed"
    assert "## For next time" in closed["article"]


def test_change_needs_checks_and_client_approval(session):
    url = "/api/tickets/mail-forwarding"
    assert post(f"{url}/apply", session, client_approved=True).status_code == 409
    post(f"{url}/check", session)
    assert post(f"{url}/apply", session, client_approved=False).status_code == 409


def test_cannot_close_before_verification(session):
    post("/api/tickets/phone-blocked/check", session)
    response = post("/api/tickets/phone-blocked/close", session, root_cause="A cause long enough to record.")
    assert response.status_code == 409


def test_one_visitor_does_not_change_another(session):
    post("/api/tickets/no-address/check", session)
    post("/api/tickets/no-address/apply", session, client_approved=True)
    other = {"X-Session": uuid.uuid4().hex}
    findings = post("/api/tickets/no-address/check", other).json()["before"]
    assert not any(f["ok"] for f in findings)


def test_unknown_ticket(session):
    assert client.get("/api/tickets/nope", headers=session).status_code == 404
