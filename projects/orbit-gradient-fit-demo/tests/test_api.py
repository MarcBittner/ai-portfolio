from fastapi.testclient import TestClient

from orbitfit.api import app

client = TestClient(app)


def test_page_and_every_endpoint_answer():
    assert "Start the tour" in client.get("/").text
    assert client.get("/health").json() == {"ok": True}
    assert len(client.get("/api/fit").json()["parameters"]) == 4
    assert len(client.get("/api/gradients").json()["rows"]) == 4
    assert len(client.get("/api/shadow").json()["rows"]) == 2
    assert len(client.get("/api/steps").json()["rows"]) == 15


def test_out_of_range_input_names_the_field():
    r = client.get("/api/fit?noise_m=0")
    assert r.status_code == 422 and r.json()["detail"][0]["loc"][-1] == "noise_m"
