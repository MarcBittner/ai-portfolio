from fastapi.testclient import TestClient

from keylease.api import app

c = TestClient(app)


def test_health_and_page():
    assert c.get("/health").json()["ok"]
    assert "signing-key-lease-broker" in c.get("/").text


def test_guided_path():
    r = c.post("/api/a/lease", json={"service": "tx-sender-1", "key": "fee-payer", "ttl_s": 3600}).json()
    assert r["decision"] == "allow"
    assert c.post("/api/a/sign", json={"lease": r["lease"]["id"], "caller": "tx-sender-1"}).json()["ok"]
    assert c.post("/api/a/lease", json={"service": "rpc-edge", "key": "fee-payer"}).json()["decision"] == "deny"
    assert c.post("/api/a/note").status_code == 409
    assert c.post("/api/a/drill/tx-sender-1").json()["passed"]
    assert c.post("/api/a/note").json()["tier"] == "offline"
    t = c.post("/api/a/tamper").json()
    assert t["detected_at"] == t["entry"]
    assert c.get("/api/a/state").json()["bad_entry"] is None


def test_unknowns_and_isolation():
    assert c.post("/api/b/drill/nope").status_code == 404
    assert c.post("/api/b/tamper").status_code == 409
    assert c.get("/api/eval").json()["ok"]
    assert c.get("/api/b/state").json()["leases"] == []
