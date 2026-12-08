from fastapi.testclient import TestClient

from dc_copilot.api import app

client = TestClient(app)


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "datacenter-integration-copilot" in client.get("/").text


def test_generate_clean_and_broken():
    ok = client.post("/api/generate", json={"customer": "harbor"}).json()
    assert ok["status"] == "ready" and ok["artifact"]
    bad = client.post("/api/generate", json={"customer": "northfield"}).json()
    assert bad["status"] == "blocked" and bad["artifact"] is None and bad["validation"]["failing"]


def test_diagnose_device_and_pasted_log():
    d = client.post("/api/diagnose", json={"customer": "northfield", "device": "pdu-n1"}).json()
    assert d["cause"] == "firewall_block" and d["note"]["source"].startswith("offline")
    p = client.post(
        "/api/diagnose", json={"customer": "northfield", "log": "collector poll timeout"}
    ).json()
    assert p["cause"] == "inconclusive"


def test_unknown_customer_and_device():
    assert client.post("/api/analyze", json={"customer": "nope"}).status_code == 404
    assert (
        client.post("/api/diagnose", json={"customer": "harbor", "device": "zz"}).status_code == 404
    )


def test_analyze_and_eval():
    a = client.post("/api/analyze", json={"customer": "lakeside"}).json()
    assert any(r["id"] == "unknown-model" for r in a["risks"])
    assert client.get("/api/eval").json()["gate_pass"] is True


def test_llm_flag_without_gateway_stays_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    g = client.post("/api/generate", json={"customer": "lakeside", "use_llm": True}).json()
    assert g["status"] == "ready"
