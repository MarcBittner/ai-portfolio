from fastapi.testclient import TestClient
from lake_desk.api import app

c = TestClient(app)


def test_health_and_guided_path():
    assert c.get("/health").status_code == 200
    c.post("/api/reset")
    c.post("/api/produce", json={"n": 1200})
    c.post("/api/step", json={"rounds": 30})
    s = c.post("/api/crash", json={"worker": 0}).json()
    assert s["dead"] == [0]
    s = c.post("/api/step", json={"rounds": 30}).json()
    assert s["total_lag"] == 0 and s["silver"] > 1000
    assert c.post("/api/sql", json={"sql": "DROP TABLE silver"}).status_code == 400
    assert c.get("/").status_code == 200
