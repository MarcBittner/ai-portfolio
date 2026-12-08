from fastapi.testclient import TestClient

from fadp import llm
from fadp.api import app

client = TestClient(app)


def fake(text, tier="free"):
    return lambda *a, **k: llm.Reply(text, tier, "model-x")


def first(cls, **q):
    return next(c for c in client.get("/api/queue", params=q).json()["cases"] if c["cls"] == cls)


def test_health_page_and_queue():
    assert client.get("/health").json()["ok"] is True
    assert "flow-abuse-detection-platform" in client.get("/").text
    q = client.get("/api/queue").json()
    assert {c["cls"] for c in q["cases"]} == {"scan", "c2", "spam", "proxy", "ddos"}
    assert "truth" not in str(q)
    assert client.get("/api/queue", params={"sampling": 7}).status_code == 404


def test_registry_toggle_changes_the_queue():
    on = client.get("/api/queue").json()
    off = client.get("/api/queue", params={"registry": False}).json()
    assert len(off["cases"]) > len(on["cases"]) and on["suppressed"]


def test_case_evidence_and_unknown_ids():
    h = first("c2")["host"]
    c = client.get(f"/api/case/{h}").json()
    assert client.get("/api/evidence", params={"id": c["evidence"][0]["id"]}).status_code == 200
    assert client.get("/api/evidence", params={"id": "f:99999999"}).status_code == 404
    assert client.get("/api/case/10.9.9.9").status_code == 404


def test_rtbh_refused_over_http_and_human_action_gated():
    h = {"x-session": "api-test"}
    shared = next(c["host"] for c in client.get("/api/queue").json()["cases"] if c["features"].get("subtype") == "syn-flood")
    r = client.post("/api/actions/propose", json={"host": shared, "action": f"{shared}:rtbh"}, headers=h)
    assert r.status_code == 409 and "shared" in r.json()["detail"]
    spam = first("spam")["host"]
    sus = {"host": spam, "action": f"{spam}:suspend"}
    assert client.post("/api/actions/propose", json=sus, headers=h).json()["status"] == "proposed"
    run = {"action": sus["action"], "approve": True}
    assert client.post("/api/actions/execute", json=run, headers=h).status_code == 409
    assert client.post("/api/actions/decide", json=run, headers=h).json()["status"] == "executed (simulated)"
    assert client.get("/api/actions/state", headers=h).json()["chain_ok"] is True


def test_brief_offline_and_validator(monkeypatch):
    c = first("spam")
    body = {"host": c["host"]}
    assert client.post("/api/brief", json=body).json()["source"].startswith("offline rules")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", fake(f"Host {c['host']} sends bulk mail.", "fallback"))
    r = client.post("/api/brief", json={**body, "use_llm": True}).json()
    assert r["text"].startswith("Host") and "small fallback model" in r["source"] or "model-x" in r["source"]
    monkeypatch.setattr(llm, "chat", fake(f"Host {c['host']} sent 99999 messages."))
    r = client.post("/api/brief", json={**body, "use_llm": True}).json()
    assert "rejected by the validator" in r["source"]


def test_appeal_endpoint_and_eval():
    mailer = next(c["host"] for c in client.get("/api/queue", params={"registry": False}).json()["cases"] if c["kind"] == "newsletter")
    assert client.post("/api/appeal", json={"host": mailer}).json()["decision"] == "restore"
    assert client.get("/api/eval").json()["passed"] is True
    assert client.get("/api/policy").json()["classes"]["ddos"]
