import json

from django.test import Client

from guideagent import listing, web  # noqa: F401


def test_library_endpoint_stays_inside_its_query_budget():
    naive, tuned, cached = (listing.measure(p) for p in ("naive", "tuned", "cached"))
    assert naive["rows"] == tuned["rows"] == cached["rows"]
    assert tuned["queries"] <= listing.QUERY_BUDGET
    assert cached["queries"] == 0
    assert naive["queries"] > 100


def test_routes():
    c = Client()
    assert c.get("/health").status_code == 200
    assert b"captured" in c.get("/").content.lower()
    assert len(c.get("/api/catalog").json()["guides"]) == 4
    r = c.post("/api/run", json.dumps({"request": "We need 12 seats", "version": "renamed"}), content_type="application/json")
    assert r.json()["outcome"] == "done"
    assert c.post("/api/run", "{", content_type="application/json").status_code == 400
    assert c.post("/api/run", json.dumps({"version": "nope"}), content_type="application/json").status_code == 400
    assert c.get("/api/eval").json()["summary"]["release"] == "ship"
    assert c.get("/api/performance").json()["same_response"]
