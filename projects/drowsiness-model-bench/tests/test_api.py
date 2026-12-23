from fastapi.testclient import TestClient

from drowsybench.api import app

client = TestClient(app)


def test_drive_and_calibration():
    drive = client.get("/api/drive", params={"pid": 144}).json()
    assert len(drive["probability"]) == len(drive["label"]) == 40
    cal = client.post("/api/calibrate", json={"pid": 144, "shots": 3}).json()
    assert len(cal["support"]) == 6
    assert cal["after"]["windows"] == 34


def test_training_people_are_refused():
    assert client.get("/api/drive", params={"pid": 1}).status_code == 422


def test_release_gate_holds_and_releases():
    loose = client.post("/api/release", json={"budget_ms": 1000, "max_kb": 1000, "max_missed": 1}).json()
    assert loose["decision"] == "release" and len(loose["manifest"]["sha256"]) == 64
    assert client.get(loose["download"]).status_code == 200
    tight = client.post("/api/release", json={"budget_ms": 1000, "max_kb": 1, "max_missed": 1}).json()
    assert tight["decision"] == "hold"


def test_missing_build_is_refused():
    assert client.post("/api/release", json={"model": "trees", "variant": "int8"}).status_code == 422
