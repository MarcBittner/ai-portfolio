from fastapi.testclient import TestClient

from vaulthealth.api import app

c = TestClient(app)


def post(path, **kw):
    return c.post(path, json={"scenario": "rack-power", "session": "t", **kw})


def test_guided_path():
    assert c.get("/health").json()["ok"]
    assert c.get("/").status_code == 200
    assert post("/api/board").json()["alerts"]
    assert post("/api/incident").json()["declared"]
    assert post("/api/apply").status_code == 409
    assert post("/api/approve", mode="all").status_code == 422
    before = post("/api/plan").json()["backlog"]
    assert post("/api/approve").status_code == 200
    assert post("/api/apply").status_code == 200
    assert post("/api/plan").json()["backlog"] < before
    assert "vault_spare_shards" in c.get("/metrics").text
    assert post("/api/board", scenario="nope").status_code == 404
