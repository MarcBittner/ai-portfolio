from fastapi.testclient import TestClient

from golivecheck import engine, sample
from golivecheck.api import app

client = TestClient(app)


def test_replay_and_no_store():
    res = client.post("/api/replay", json={"fixes": engine.FIX_IDS})
    assert res.json()["ready"] is True
    assert res.headers["cache-control"] == "private, no-store"


def test_wrong_input_is_named():
    assert client.post("/api/replay", json={"fixes": ["x"]}).status_code == 422
    res = client.post("/api/message", json={"hl7": "nope"})
    assert res.status_code == 422 and res.json()["detail"].startswith("MSH")
    assert client.post("/api/message", json={"hl7": "x" * 30_000}).status_code == 413
    assert client.post("/api/message", json={"hl7": sample.EXAMPLE, "fixes": ["ranges"]}).json()["queue"] == "urgent"
