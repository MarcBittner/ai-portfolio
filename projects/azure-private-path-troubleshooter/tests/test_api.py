from fastapi.testclient import TestClient

from privpath.api import app

client = TestClient(app)


def test_page_health_and_tickets():
    assert "Azure private path troubleshooter" in client.get("/").text
    assert client.get("/health").json() == {"status": "ok"}
    assert len(client.get("/api/tickets").json()) == 4


def test_change_request_only_for_a_fix_that_passes():
    ok = client.get("/api/tickets/INC-4182/fixes/private/change-request")
    assert "Blocked at DNS" in ok.json()["markdown"]
    assert client.get("/api/tickets/INC-4182/fixes/quick/change-request").status_code == 409


def test_unknown_ids_are_404():
    assert client.get("/api/tickets/INC-0/trace").status_code == 404
    assert client.get("/api/tickets/INC-4182/fixes/nope").status_code == 404
