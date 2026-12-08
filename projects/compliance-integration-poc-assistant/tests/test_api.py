from fastapi.testclient import TestClient

from poc_assistant.api import app

client = TestClient(app)


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "compliance-integration-poc-assistant" in client.get("/").text


def test_customers_hide_samples():
    ids = [c["id"] for c in client.get("/api/customers").json()]
    assert ids == ["meridian", "tallgrass", "harborview"]
    assert "samples" not in client.get("/api/customers/meridian").json()


def test_generate_clean_and_broken():
    ok = client.post("/api/generate", json={"customer": "meridian"}).json()
    assert ok["status"] == "ready" and ok["artifact"] and ok["draft"]["access_request"]["source"].startswith("offline")
    bad = client.post("/api/generate", json={"customer": "harborview"}).json()
    assert bad["status"] == "blocked" and bad["artifact"] is None and bad["validation"]["failing"]


def test_diagnose_connector_and_pasted_log():
    d = client.post("/api/diagnose", json={"customer": "harborview", "connector": "aws"}).json()
    assert d["cause"] == "scp_explicit_deny" and d["note"]["source"].startswith("offline")
    p = client.post("/api/diagnose", json={"customer": "harborview", "log": "poll timeout"}).json()
    assert p["cause"] == "inconclusive"


def test_unknown_customer_and_connector():
    assert client.post("/api/analyze", json={"customer": "nope"}).status_code == 404
    assert client.post("/api/diagnose", json={"customer": "meridian", "connector": "zz"}).status_code == 404


def test_analyze_and_eval():
    a = client.post("/api/analyze", json={"customer": "harborview"}).json()
    assert any(r["id"] == "scp" for r in a["risks"]) and a["coverage"][0]["pct"] == 71
    assert client.get("/api/eval").json()["gate_pass"] is True


def test_llm_flag_without_gateway_stays_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    g = client.post("/api/generate", json={"customer": "tallgrass", "use_llm": True}).json()
    assert g["status"] == "ready"
