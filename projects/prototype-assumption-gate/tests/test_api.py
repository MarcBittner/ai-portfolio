import pytest
from fastapi.testclient import TestClient

from promogate.api import app


@pytest.fixture()
def client():
    c = TestClient(app)
    c.post("/api/reset")
    return c


def post(client, capability, version):
    return client.post("/api/promote", json={"capability": capability, "version": version})


def test_broken_assumption_blocks_release(client):
    response = post(client, "orbit", "rk4")
    assert response.status_code == 409
    assert response.json()["detail"]["failed"] == ["Energy stays bounded over 300 orbits"]
    assert client.get("/api/records").json() == []


def test_passing_rewrite_writes_one_record(client):
    for _ in range(2):
        assert post(client, "orbit", "reuse").status_code == 200
    records = client.get("/api/records").json()
    assert [r["version"] for r in records] == ["reuse"]
    assert client.get("/api/board").json()[0]["promoted"] == "reuse"


def test_prototype_and_unknown_are_refused(client):
    assert post(client, "orbit", "prototype").status_code == 409
    assert post(client, "orbit", "nope").status_code == 404
    assert client.get("/health").json() == {"ok": True}
