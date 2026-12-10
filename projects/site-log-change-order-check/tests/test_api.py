from fastapi.testclient import TestClient

from sitelog.api import app

client = TestClient(app)


def run(key):
    s = next(x for x in client.get("/api/sites").json()["sites"] if x["id"] == key)
    body = {"change_order": s["change_order"], "daily_log": s["daily_log"], "use_model": False}
    return client.post("/api/check", json=body)


def test_health_and_page():
    assert client.get("/health").json() == {"status": "ok"}
    assert "change order" in client.get("/").text


def test_mismatch_needs_a_reason_to_approve():
    rid = run("harbor").json()["id"]
    body = {"id": rid, "action": "approve", "name": "Reviewer"}
    assert client.post("/api/decide", json=body).status_code == 409
    ok = client.post("/api/decide", json={**body, "reason": "Owner agreed to the added boards"})
    assert ok.json()["override"] is True
    assert client.post("/api/decide", json=body).status_code == 409


def test_clean_job_approves_and_portfolio_sorts_by_money():
    r = run("ridge").json()
    assert r["decision"] == "match"
    assert client.post("/api/decide", json={"id": r["id"], "action": "approve", "name": "R"}).status_code == 200
    money = [s["unwritten_cents"] + s["unsupported_cents"] for s in client.get("/api/portfolio").json()["sites"]]
    assert money == sorted(money, reverse=True)


def test_bad_change_order_is_422():
    assert client.post("/api/check", json={"change_order": "x", "daily_log": "y"}).status_code == 422
