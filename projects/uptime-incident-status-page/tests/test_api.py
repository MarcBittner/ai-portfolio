from fastapi.testclient import TestClient

from pageline.api import app

client = TestClient(app)


def test_pages_load():
    assert client.get("/").status_code == 200
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/api/scenarios").json()["scenarios"]) == 5
    assert len(client.get("/api/eval").json()["rows"]) == 5


def test_investigate_and_publish():
    r = client.post("/api/investigate", json={"scenario": "bad-deploy"}).json()
    assert r["cause"]["cause"] == "bad_deploy"
    ok = client.post("/api/publish", json={"scenario": "bad-deploy", "text": r["drafts"]["update"]["text"]}).json()
    assert ok["published"]
    bad = client.post("/api/publish", json={"scenario": "bad-deploy", "text": "Checkout is fixed."}).json()
    assert not bad["published"]


def test_blip_has_nothing_to_publish():
    r = client.post("/api/investigate", json={"scenario": "blip"}).json()
    assert r["cause"] is None
    assert not client.post("/api/publish", json={"scenario": "blip", "text": "Sign-in is down."}).json()["published"]


def test_unknown_scenario():
    assert client.post("/api/investigate", json={"scenario": "nope"}).status_code == 404
