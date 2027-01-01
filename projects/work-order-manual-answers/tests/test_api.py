from fastapi.testclient import TestClient

from manualdesk import api


def body(**kw):
    return {"order": 4102, "change": "", "limit": 0.5, **kw}


def test_health_page_and_one_question():
    client = TestClient(api.app)
    assert client.get("/health").status_code == 200
    assert "<h1>" in client.get("/").text
    out = client.post("/api/ask", json=body()).json()
    assert out["source"] == "recorded" and out["steps"] and out["spent"] > 0


def test_visitors_do_not_share_their_spending_and_reset_clears_it():
    first, second = TestClient(api.app), TestClient(api.app)
    spent = first.post("/api/ask", json=body()).json()["spent"]
    assert second.get("/api/start").json()["spent"] == 0
    assert first.get("/api/start").json()["spent"] == spent
    first.post("/api/reset")
    assert first.get("/api/start").json()["spent"] == 0


def test_a_lowered_limit_stops_the_next_question():
    client = TestClient(api.app)
    client.post("/api/ask", json=body())
    out = client.post("/api/ask", json=body(limit=0.02)).json()
    assert out["stopped"] and "no model was called" in out["headline"]


def test_unknown_input_is_refused():
    client = TestClient(api.app)
    assert client.post("/api/ask", json=body(order=1)).status_code == 422
    assert client.post("/api/ask", json=body(change="out:999")).status_code == 422
    assert client.post("/api/ask", json=body(limit=99)).status_code == 422
