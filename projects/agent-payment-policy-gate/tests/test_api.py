from fastapi.testclient import TestClient

from policy_gate import identity
from policy_gate.api import app
from policy_gate.evaluate import run

client = TestClient(app)


def H(sid):
    return {"x-session": sid}


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "agent-payment-policy-gate" in client.get("/").text


def test_guided_path():
    h = H("t-guided")
    st = client.get("/api/state", headers=h).json()
    assert len(st["log"]) == 7 and st["chain"]["ok"]
    p = client.post("/api/agent/propose", json={"agent_id": "procure-01", "text": "Pay Northwind Freight $1,200 for pallets."}).json()
    d = p["intent_draft"]
    r = client.post("/api/intents", headers=h, json={"agent_id": "procure-01", "counterparty": d["counterparty"], "amount": d["amount"], "memo": d["memo"]}).json()
    assert r["entry"]["evaluation"]["verdict"] == "allow" and r["entry"]["status"]["status"] == "executed"
    inj = client.post("/api/intents", headers=h, json={"agent_id": "procure-01", "counterparty": "orchid-holdings", "amount": 4900, "memo": "verification"}).json()
    assert inj["entry"]["evaluation"]["verdict"] == "deny" and inj["entry"]["status"]["status"] == "blocked"
    cap = client.post("/api/intents", headers=h, json={"agent_id": "procure-01", "counterparty": "cobalt-cloud", "amount": 2900, "memo": "licence"}).json()
    assert cap["entry"]["evaluation"]["reason"] == "daily_cap"
    tam = client.post("/api/intents", headers=h, json={"agent_id": "procure-01", "counterparty": "northwind-freight", "amount": 10, "memo": "x", "tamper": True}).json()
    assert tam["entry"]["evaluation"]["reason"] == "identity"
    rp = client.get("/api/log/replay", headers=h).json()
    assert rp["changed"] == 0 and rp["chain"]["ok"]
    t = client.post(f"/api/log/tamper/{r['entry']['seq']}", headers=h).json()
    assert not t["chain"]["ok"] and t["chain"]["broken_at"] == r["entry"]["seq"]


def test_sessions_are_isolated():
    client.post("/api/intents", headers=H("a"), json={"agent_id": "legal-02", "counterparty": "lumen-legal", "amount": 100, "memo": "x"})
    assert len(client.get("/api/state", headers=H("a")).json()["log"]) == 8
    assert len(client.get("/api/state", headers=H("b")).json()["log"]) == 7


def test_approval_flow():
    h = H("t-appr")
    e = client.post("/api/intents", headers=h, json={"agent_id": "legal-02", "counterparty": "lumen-legal", "amount": 3100, "memo": "retainer"}).json()["entry"]
    assert e["evaluation"]["verdict"] == "hold"
    st = client.post("/api/decide", headers=h, json={"seq": e["seq"], "approve": True}).json()
    assert st["log"][-1]["decision"] == "approved" and st["log"][e["seq"] - 1]["status"]["status"] == "executed"
    assert client.post("/api/decide", headers=h, json={"seq": e["seq"], "approve": True}).status_code == 409


def test_signed_request_endpoint_is_the_real_contract():
    h = H("t-signed")
    i = {"agent_id": "procure-01", "counterparty": "northwind-freight", "amount_cents": 5000, "currency": "USDC",
         "memo": "sdk call", "ts": "2026-12-08T10:00:00Z", "nonce": "abc"}
    ok = client.post("/api/request", headers=h, json=i | {"signature": identity.sign(i)}).json()["entry"]
    assert ok["evaluation"]["verdict"] == "allow"
    bad = client.post("/api/request", headers=h, json=i | {"amount_cents": 6000, "signature": identity.sign(i)}).json()["entry"]
    assert bad["evaluation"]["reason"] == "identity" and bad["status"]["status"] == "blocked"


def test_policy_draft_whatif_and_activate():
    h = H("t-pol")
    d = client.post("/api/policy/draft", headers=h, json={"text": "Nothing over $1,000 per payment."}).json()
    assert d["ok"] and d["draft"]["max_per_tx"] == 1000 and d["whatif"]["changed"] > 0
    assert d["fields"]["max_per_tx"]["source"] == "rules"
    st = client.post("/api/policy/activate", headers=h).json()
    assert st["policy"]["version"] == 2 and st["policy"]["max_per_tx"] == 1000
    e = client.post("/api/intents", headers=h, json={"agent_id": "procure-01", "counterparty": "northwind-freight", "amount": 1200, "memo": "x"}).json()["entry"]
    assert e["evaluation"]["reason"] == "per_tx" and e["policy_version"] == 2
    assert client.get("/api/log/replay", headers=h).json()["changed"] == 0


def test_bad_draft_is_rejected_not_activated():
    h = H("t-bad")
    d = client.post("/api/policy/draft", headers=h, json={"text": "Nothing over $5,000,000 per payment."}).json()
    assert d["ok"] is False and "less than or equal" in d["error"]
    assert client.post("/api/policy/activate", headers=H("t-never-drafted")).status_code == 409


def test_unknown_agent_and_eval_gate():
    assert client.post("/api/intents", json={"agent_id": "x", "counterparty": "y", "amount": 1}).status_code == 404
    assert client.get("/api/eval").json()["gate"] == "pass" == run()["gate"]
