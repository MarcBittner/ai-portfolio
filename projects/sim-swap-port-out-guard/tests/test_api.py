def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_flow_and_audit(client):
    cid = "port-after-email-change"
    r = client.post("/api/run", json={"case": cid}).json()
    assert r["chosen"] == "deterministic" and r["deterministic"]["result"]["plan"]
    d = client.post("/api/decide", json={"run": r["id"], "approve": True}).json()
    assert d["decision"] == "approved" and d["simulated"]
    assert client.post("/api/decide", json={"run": r["id"], "approve": True}).status_code == 409
    assert client.get("/api/audit").json()[-1]["case"] == cid


def test_abstain_has_nothing_to_approve(client):
    from simguard.domain import ABSTAIN
    for cid in ABSTAIN:
        r = client.post("/api/run", json={"case": cid}).json()
        assert r["abstain"] and r["chosen"] is None
        assert client.post("/api/decide", json={"run": r["id"], "approve": True}).status_code == 404


def test_unknown_case(client):
    assert client.post("/api/run", json={"case": "nope"}).status_code == 404


def test_bad_and_eval(client):
    for b in client.get("/api/bad-proposals").json():
        assert client.post("/api/bad-proposals", json={"id": b["id"]}).json()["accepted"] is False
    assert client.get("/api/eval").json()["gate"] is True
    assert client.get("/").status_code == 200


def test_blocked_request_cannot_be_approved(client):
    r = client.post("/api/run", json={"case": "takeover-sim-swap"}).json()
    assert client.post("/api/decide", json={"run": r["id"], "approve": True}).status_code == 403
    assert client.post("/api/decide", json={"run": r["id"], "approve": False}).json()["decision"] == "rejected"


def test_audit_chain_detects_edits(client):
    for cid in ("own-upgrade", "port-after-email-change"):
        r = client.post("/api/run", json={"case": cid}).json()
        client.post("/api/decide", json={"run": r["id"], "approve": True})
    assert client.get("/api/audit/verify").json()["intact"] is True
    bad = client.get("/api/audit/tamper-test").json()
    assert bad["intact"] is False and bad["broken_at"] == 1
    assert client.get("/api/audit/verify").json()["intact"] is True
