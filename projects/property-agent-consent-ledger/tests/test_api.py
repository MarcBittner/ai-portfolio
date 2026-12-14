from fastapi.testclient import TestClient

from consent_ledger.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json() == {"ok": True}
    assert "consent" in c.get("/").text.lower()


def test_flow():
    r = c.post("/api/run", json={"scenario": "quotes"}).json()
    assert r["status"] == "waiting"
    r = c.post(f"/api/run/{r['id']}/approve", json={}).json()
    assert r["status"] == "finished" and len(r["outbox"]) == 2
    r = c.post(f"/api/run/{r['id']}/undo", json={"step": 1}).json()
    assert r["outbox"][0]["withdrawn"]
    t = c.post(f"/api/run/{r['id']}/tamper").json()
    assert t["verify"]["ok"] is False


def test_actor_override_and_bad_input():
    r = c.post("/api/run", json={"scenario": "quotes", "actor": "sam"}).json()
    assert r["outbox"] == [] and r["status"] in ("finished", "waiting")
    assert c.post("/api/run", json={"scenario": "nope"}).status_code == 400
    assert c.get("/api/run/missing").status_code == 404
    assert c.post(f"/api/run/{r['id']}/undo", json={"step": 0}).status_code == 400


def test_eval():
    d = c.get("/api/eval").json()
    assert d["passed"] == d["total"] == 10
