from fastapi.testclient import TestClient

from change_router.api import app

c = TestClient(app)


def test_health_and_ui():
    assert c.get("/health").json()["status"] == "ok"
    assert "Customer AI change router" in c.get("/").text


def test_request_and_unknown():
    assert c.get("/api/requests/vpc-endpoint").json()["route"] == "extension"
    assert c.get("/api/requests/nope").status_code == 404


def test_custom_route():
    r = c.post("/api/route", json={"title": "Add a new report", "core": False, "generic": 0}).json()
    assert r["route"] == "customer_module"
    r = c.post("/api/route", json={"title": "Different thing", "core": True, "generic": 4, "pii": True}).json()
    assert r["route"] == "upstream" and r["blocking"]


def test_custom_validation():
    assert c.post("/api/route", json={"title": "x", "core": True, "generic": 9}).status_code == 422
