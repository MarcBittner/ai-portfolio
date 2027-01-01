from fastapi.testclient import TestClient

from disclosureclock.api import app

client = TestClient(app)


def test_health_and_page():
    assert client.get("/health").json() == {"ok": True}
    assert "Work out the plan" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200


def test_plan_and_change_do_not_stick():
    first = client.post("/api/plan", json={"report": "only-us"}).json()
    late = client.post("/api/plan", json={"report": "only-us", "change": "slip"}).json()
    assert late["changes"]
    assert client.post("/api/plan", json={"report": "only-us"}).json() == first


def test_bad_input_is_refused():
    assert client.post("/api/plan", json={"report": "x" * 500}).status_code == 422
    assert client.post("/api/plan", json={"report": "public", "change": "early"}).status_code == 409
