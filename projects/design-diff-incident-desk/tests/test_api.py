from fastapi.testclient import TestClient

from ddi_desk.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").status_code == 200
    assert "design" in c.get("/").text.lower()


def test_samples_round_trip():
    s = c.get("/api/samples").json()
    d = c.post("/api/design", json={"facts": s["design"]["storm"]["facts"]}).json()
    assert d["verdict"] == "HOLD"
    f = c.post("/api/diff", json={"diff": s["diff"]["charge"]["diff"]}).json()
    assert f["comments"]
    i = c.post("/api/incident", json={"log": s["incident"]["pool"]["log"]}).json()
    assert i["cause_id"] == "pool-exhausted"
