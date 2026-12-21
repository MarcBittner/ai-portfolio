from viewerlab.acceptance import CHECKS
from viewerlab.ticket import TICKET


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_chat_poll_and_send_round_trip(client):
    first = client.get("/api/chat").json()
    assert first["messages"] and first["last_id"] == first["messages"][-1]["id"]
    sent = client.post("/api/chat", json={"sid": "abcd1234", "text": "hi chat"})
    assert sent.status_code == 200 and sent.json()["kind"] == "you"
    again = client.get("/api/chat", params={"after": first["last_id"]}).json()
    assert [m["text"] for m in again["messages"]] == ["hi chat"]


def test_rate_limited_send_returns_429_with_retry_after(client):
    body = {"sid": "abcd1234", "text": "one"}
    client.post("/api/chat", json=body)
    r = client.post("/api/chat", json={**body, "text": "two"})
    assert r.status_code == 429 and r.headers["retry-after"] == "2"
    assert r.json()["code"] == "slow_down"


def test_rejected_text_returns_422_with_a_message(client):
    r = client.post("/api/chat", json={"sid": "abcd1234", "text": "visit http://x.example"})
    assert r.status_code == 422 and "Links" in r.json()["message"]


def test_negative_after_is_refused(client):
    assert client.get("/api/chat", params={"after": -1}).status_code == 422


def test_every_server_criterion_in_the_ticket_has_a_check_and_passes(client):
    server = [c["id"] for c in TICKET["criteria"] if c["where"] == "server"]
    assert sorted(server) == sorted(CHECKS)
    for cid in server:
        r = client.post(f"/api/acceptance/{cid}").json()
        assert r["pass"], r


def test_unknown_check_is_404(client):
    assert client.post("/api/acceptance/NOPE").status_code == 404
