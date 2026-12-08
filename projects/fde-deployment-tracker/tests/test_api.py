from fastapi.testclient import TestClient

from fde_tracker.api import app

client = TestClient(app)


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "fde-deployment-tracker" in client.get("/").text


def test_generate_clean_and_broken():
    ok = client.post("/api/generate", json={"customer": "alder"}).json()
    assert ok["status"] == "ready" and ok["artifact"]
    bad = client.post("/api/generate", json={"customer": "cinder"}).json()
    assert bad["status"] == "blocked" and bad["artifact"] is None and bad["validation"]["failing"]


def test_diagnose_recorded_and_pasted_log():
    d = client.post("/api/diagnose", json={"customer": "cinder"}).json()
    assert d["cause"] == "secret_rotation" and d["explain"]["source"].startswith("offline")
    p = client.post("/api/diagnose", json={"customer": "cinder", "log": "poll timeout"}).json()
    assert p["cause"] == "inconclusive"


def test_unknown_customer():
    assert client.post("/api/analyze", json={"customer": "nope"}).status_code == 404


def test_analyze_includes_plan_drift_and_gaps():
    a = client.post("/api/analyze", json={"customer": "brightwave"}).json()
    assert a["risks"] and a["drift"] and a["model"]["added"] == 0
    assert any(g["tag"] == "ip_allowlist" for g in a["gaps"])


def test_playbooks_and_eval():
    assert len(client.get("/api/playbooks").json()["playbooks"]) == 4
    e = client.get("/api/eval").json()
    assert e["gate_pass"] is True and e["validator"]["false_ready"] == 0


def test_llm_flag_without_gateway_stays_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    a = client.post("/api/analyze", json={"customer": "alder", "use_llm": True}).json()
    assert a["model"]["source"].startswith("offline")
