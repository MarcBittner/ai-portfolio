from fastapi.testclient import TestClient

from deploy_kit.api import app

c = TestClient(app)


def test_health_and_ui():
    assert c.get("/health").json() == {"ok": True}
    assert "Engineering deployment kit" in c.get("/").text


def test_run_and_unknown_customer():
    r = c.post("/api/run", json={"customer": "epc"}).json()
    assert r["delivered"] is False and r["sized"]["cooling_units"] == 11
    assert c.post("/api/run", json={"customer": "nope"}).status_code == 404
    assert len(c.get("/api/customers").json()) == 3
