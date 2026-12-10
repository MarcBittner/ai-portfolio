def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_flow_and_audit(client):
    from gate.domain import ABSTAIN, CASES
    cid = next(c["id"] for c in CASES if c["id"] not in ABSTAIN)
    r = client.post("/api/run", json={"case": cid}).json()
    assert r["chosen"] == "deterministic" and r["deterministic"]["result"]["plan"]
    d = client.post("/api/decide", json={"run": r["id"], "approve": True}).json()
    assert d["decision"] == "approved" and d["simulated"]
    assert client.post("/api/decide", json={"run": r["id"], "approve": True}).status_code == 409
    assert client.get("/api/audit").json()[-1]["case"] == cid


def test_abstain_has_nothing_to_approve(client):
    from gate.domain import ABSTAIN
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


def test_v1_status_and_explanation(client):
    assert client.get("/v1/applications/A-1001/status").json()["record"]["status_code"] == "VERIF_PEND"
    e = client.get("/v1/applications/A-1001/explanation").json()
    assert "January 8, 2027" in e["message"] and e["written_by"] == "deterministic" and all(c["ok"] for c in e["checks"])
    assert client.get("/v1/applications/nope/status").status_code == 404


def test_v1_conflicting_record_goes_to_caseworker(client):
    e = client.get("/v1/applications/A-1006/explanation").json()
    assert e["message"] is None and e["needs_caseworker"]
    assert client.post("/v1/applications/A-1006/check", json={"message": "You are approved."}).json()["ok"] is False


def test_v1_check_own_wording(client):
    r = client.post("/v1/applications/A-1002/check", json={"message": "You are approved. You will see $300 each month."}).json()
    assert r["ok"] is False and {c["id"] for c in r["checks"] if not c["ok"]} >= {"amounts", "dates"}
