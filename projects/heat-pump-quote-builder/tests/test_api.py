import json

from django.test import Client

from test_quote import BUNGALOW


def post(client, path, body, visitor="t1"):
    return client.post(path, json.dumps(body), content_type="application/json", headers={"x-visitor-id": visitor})


def test_quote_then_book_shows_on_the_board():
    c = Client()
    q = post(c, "/api/quote", {"facts": BUNGALOW}).json()
    booking = {"facts": BUNGALOW, "customer": "A", "crew": q["slot"]["crew"], "days": q["slot"]["days"], "total": 1}
    assert post(c, "/api/book", booking).status_code == 201
    assert post(c, "/api/book", booking).status_code == 409
    jobs = c.get("/api/board", headers={"x-visitor-id": "t1"}).json()["jobs"]
    assert [j["total"] for j in jobs] == [q["total"]]
    assert c.get("/api/board", headers={"x-visitor-id": "other"}).json()["jobs"] == []


def test_missing_fact_and_bad_input():
    c = Client()
    r = post(c, "/api/quote", {"facts": {**BUNGALOW, "panel_amps": None}})
    assert r.status_code == 422 and r.json()["missing"] == ["panel_amps"]
    assert post(c, "/api/read", {"notes": ""}).status_code == 400
    assert post(c, "/api/read", {"notes": "x" * 3000}).status_code == 400
    assert post(c, "/api/quote", {"facts": [1]}).status_code == 422


def test_pages():
    c = Client()
    assert c.get("/health").status_code == 200
    assert b"Heat pump quote builder" in c.get("/").content
    assert len(c.get("/api/config").json()["samples"]) == 3
