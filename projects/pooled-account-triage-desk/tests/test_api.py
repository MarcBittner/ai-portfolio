from fastapi.testclient import TestClient

from triagedesk.api import app

client = TestClient(app)


def test_page_health_and_book():
    assert client.get("/health").status_code == 200
    assert "need a person" in client.get("/").text
    data = client.get("/api/book?hours=10").json()
    assert data["plan"]["used"] <= 10 and data["plan"]["overflow"]


def test_approve_take_and_reset():
    client.post("/api/reset")
    rows = client.get("/api/book").json()["rows"]
    draftable = next(r for r in rows if r["lane"] == "approve")
    url = f"/api/accounts/{draftable['id']}"
    assert client.post(url + "/decision", json={"action": "approve"}).json()["status"] == "approved"
    assert client.post(url + "/decision", json={"action": "take"}).json()["lane"] == "person"
    assert client.post(url + "/decision", json={"action": "send"}).status_code == 422
    client.post("/api/reset")
    assert client.get(url).json()["status"] is None


def test_queued_play_leaves_person_accounts_alone():
    client.post("/api/reset")
    theme = client.get("/api/themes").json()[0]
    out = client.post(f"/api/themes/{theme['key']}/queue").json()
    assert out["invited"] + out["held_for_person"] == len(theme["accounts"])
