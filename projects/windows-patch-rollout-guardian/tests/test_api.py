import json

from fastapi.testclient import TestClient

from patchguard.api import app

c = TestClient(app)


def test_health_and_page():
    assert c.get("/health").json()["devices"] == 72
    assert "Windows patch rollout guardian" in c.get("/").text


def test_policy_endpoint_default_and_invalid():
    cfg = c.get("/api/config").json()
    ok = c.post("/api/policy", json={"text": cfg["policy"]}).json()
    assert ok["valid"] and len(ok["rings"]) == 4 and any(d["gap"] for d in ok["devices"])
    bad = c.post("/api/policy", json={"text": json.dumps({"rings": []})}).json()
    assert not bad["valid"] and bad["errors"]


def test_query_flow():
    r = c.post("/api/query", json={"question": "Which machines have BitLocker off?"}).json()
    assert {x["host"] for x in r["result"]["rows"]} == {"WS-0056", "WS-0063"}
    r = c.post("/api/query", json={"sql": "SELECT * FROM hosts"}).json()
    assert r["result"] is None and r["lint"][0]["rule"] == "select-star"
    r = c.post("/api/query", json={"sql": "SELECT nope FROM hosts WHERE ring = 1"}).json()
    assert r["lint"][0]["rule"] == "sql-error"
    assert c.post("/api/query", json={}).status_code == 422


def test_proposal_requires_approval_and_is_audited():
    cid = c.get("/api/clusters").json()[0]["id"]
    p = c.post("/api/proposals", json={"cluster": cid}).json()
    assert p["status"] == "proposed" and p["result"] is None
    done = c.post(f"/api/proposals/{p['id']}/decide", json={"action": "approve"}).json()
    assert done["status"] == "applied-simulated" and "simulated" in done["result"]
    assert c.post(f"/api/proposals/{p['id']}/decide", json={"action": "approve"}).status_code == 409
    events = [a["event"] for a in c.get("/api/audit").json() if a.get("proposal") == p["id"]]
    assert events == ["proposed", "approved", "simulated-apply"]
    assert c.post("/api/proposals", json={"cluster": "nope"}).status_code == 404


def test_narrative_offline_and_eval():
    cid = c.get("/api/clusters").json()[0]["id"]
    n = c.post("/api/narrative", json={"cluster": cid}).json()
    assert n["source"] == "offline" and "ACTION:" in n["text"]
    assert c.get("/api/eval").json()["gate"] == "pass"
