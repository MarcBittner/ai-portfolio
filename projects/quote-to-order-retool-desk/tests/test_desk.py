from fastapi.testclient import TestClient

from desk.api import app


def client():
    return TestClient(app)


def test_run_posts_clean_quotes_and_holds_the_rest_once():
    c = client()
    first = c.post("/api/run").json()
    assert (first["posted"], first["waiting"]) == (4, 4)
    assert {h["quote"] for h in first["held"]} == {"Q-7003", "Q-7004", "Q-7005", "Q-7008"}
    again = c.post("/api/run").json()
    assert (again["posted"], again["waiting"], len(again["orders"])) == (0, 0, 4)


def test_approval_needs_a_name_and_reason_and_posts_once():
    c = client()
    c.post("/api/run")
    body = {"quote": "Q-7004", "approve": True, "who": "", "note": "ok"}
    assert c.post("/api/decide", json=body).status_code == 422
    body.update(who="Sam", note="PO received by phone")
    assert len(c.post("/api/decide", json=body).json()["orders"]) == 5
    assert c.post("/api/decide", json=body).status_code == 404


def test_visitors_do_not_share_a_desk():
    client().post("/api/run")
    assert client().get("/api/state").json()["orders"] == []


def test_lookup_cites_or_refuses(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = client()
    hit = c.post("/api/ask", json={"question": "Does a funded school order need a funding reference?"}).json()
    assert hit["source"]["id"] == "P-03"
    assert c.post("/api/ask", json={"question": "What is the cafeteria menu?"}).json()["found"] is False
