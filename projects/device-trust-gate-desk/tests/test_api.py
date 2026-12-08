from fastapi.testclient import TestClient

from device_gate.api import app

c = TestClient(app)
H = {"x-session": "t1"}


def test_health_and_index():
    assert c.get("/health").json()["ok"]
    assert "device-trust-gate-desk" in c.get("/").text


def test_guided_path():
    c.post("/api/reset", headers=H)
    r = c.post("/api/scan", json={}, headers=H).json()
    assert (r["raw"], r["verified"], len(r["tickets"])) == (14, 11, 8)
    s = c.post("/api/signin", json={"user": "omar.haddad", "app": "ledger-close"}, headers=H).json()
    assert s["decision"] == "block"
    tid = next(t["id"] for t in r["tickets"] if t["owner"] == "omar.haddad")
    assert c.post(f"/api/tickets/{tid}/decide", json={"approver": "omar.haddad", "change_ref": "C"}, headers=H).status_code == 403
    ok = c.post(f"/api/tickets/{tid}/decide", json={"approver": "priya.nair", "change_ref": "CHG-5"}, headers=H)
    assert ok.status_code == 200
    ev = c.get("/api/evidence.json", headers=H).json()
    assert ev["audit_chain_ok"]
    assert c.get("/api/state", headers=H).json()["sig"]["omar.haddad:ledger-close"] != "block"


def test_sessions_are_isolated():
    c.post("/api/reset", headers={"x-session": "a"})
    c.post("/api/scan", json={}, headers={"x-session": "a"})
    assert c.get("/api/state", headers={"x-session": "b"}).json()["tickets"] == []


def test_draft_without_gateway_is_labelled_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c.post("/api/reset", headers=H)
    r = c.post("/api/scan", json={}, headers=H).json()
    n = c.post(f"/api/tickets/{r['tickets'][0]['id']}/draft", headers=H).json()
    assert n["tier"] == "offline" and "no gateway" in n["label"]
    e = c.post("/api/signin/explain", json={"user": "omar.haddad", "app": "ledger-close"}, headers=H).json()
    assert e["tier"] == "offline" and e["decision"] == "block"


def test_unknown_inputs():
    assert c.post("/api/signin", json={"user": "x", "app": "crm"}, headers=H).status_code == 404
    assert c.post("/api/tickets/T-999/draft", headers=H).status_code == 404
    assert c.post("/api/webhooks/intune", json={"device": "d01", "state": "weird"}, headers=H).status_code == 400


def test_terraform_and_eval_endpoints():
    assert "okta_policy_device_assurance_macos" in c.get("/api/policy.tf").text
    assert c.get("/api/eval").json()["pass"]
