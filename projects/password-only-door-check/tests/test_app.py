from fastapi.testclient import TestClient

from doorcheck.app import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Check Monday" in client.get("/").text


def test_check_then_approve_then_change_of_choice_refuses_then_recovers():
    checked = client.post("/api/check", json={"choice": "site"}).json()
    assert checked["rows"] and "accounts" not in checked
    ok = client.post("/api/approve", json={"choice": "site", "fingerprint": checked["fingerprint"]})
    assert ok.status_code == 200 and ok.json()["rules"]
    stale = client.post("/api/approve", json={"choice": "ready", "fingerprint": checked["fingerprint"]})
    assert stale.status_code == 409 and "again" in stale.json()["detail"]
    again = client.post("/api/check", json={"choice": "ready"}).json()
    assert client.post("/api/approve", json={"choice": "ready", "fingerprint": again["fingerprint"]}).status_code == 200


def test_unknown_choice_and_long_text_are_rejected():
    assert client.post("/api/check", json={"choice": "off"}).status_code == 422
    assert client.post("/api/approve", json={"choice": "site", "fingerprint": "x" * 65}).status_code == 422


def test_ready_choice_lists_everyone_it_leaves_open():
    checked = client.post("/api/check", json={"choice": "ready"}).json()
    text = client.post("/api/approve", json={"choice": "ready", "fingerprint": checked["fingerprint"]}).json()["text"]
    left = text.split("Knowingly left open on Monday:")[1]
    assert "Never set up a second step: 20 open" in left
    assert "Emergency" not in left
