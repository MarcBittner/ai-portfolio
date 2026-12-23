from fastapi.testclient import TestClient

from forecastgate.app import app

client = TestClient(app)


def test_guided_path():
    client.post("/api/reset")
    assert client.get("/health").json() == {"status": "ok"}
    assert "fortnight" in client.get("/").text
    state = client.post("/api/pipeline/run", json={"feed": "clean"}).json()
    assert state["run"]["registered"] == 2
    assert client.post("/api/registry/approve", json={"version": 2}).json()["serving"] == 2
    assert client.post("/api/orders/advance", json={"market": "shift"}).json()["monitoring"]["alarm"]
    assert client.post("/api/pipeline/run", json={"feed": "clean"}).json()["run"]["registered"] == 3
    assert client.post("/api/endpoint/rollback").json()["serving"] == 1
    assert client.post("/invocations", json={"product": 1}).json()["next_14_days_units"] > 0
    client.post("/api/reset")


def test_refusals_are_explained():
    client.post("/api/reset")
    assert client.post("/api/endpoint/rollback").status_code == 409
    assert client.post("/api/registry/approve", json={"version": 9}).status_code == 409
    assert client.get("/api/forecast?product=50").status_code == 422
