from fastapi.testclient import TestClient

from linegate.api import app

client = TestClient(app)


def test_page_and_health():
    assert "Line vision release gate" in client.get("/").text
    assert client.get("/health").json() == {"ok": True}


def test_run():
    assert client.post("/api/run", json={}).json()["verdict"] == "HOLD"
    assert client.post("/api/run", json={"model": "v3"}).json()["verdict"] == "SHIP"
    bad = client.post("/api/run", json={"threshold": 2})
    assert bad.status_code == 422 and bad.json()["detail"][0]["loc"][-1] == "threshold"


def test_sample_goes_back_in():
    text = client.get("/api/sample.csv").text
    out = client.post("/api/upload", json={"csv": text})
    assert out.status_code == 200 and out.json()["verdict"] == "HOLD"
    assert out.json()["current"]["parts"] == 1500
    assert client.post("/api/upload", json={"csv": "nope"}).status_code == 422
