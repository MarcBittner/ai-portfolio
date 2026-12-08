from fastapi.testclient import TestClient

from meshdebug.api import app

client = TestClient(app)


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "mesh-vpn-connectivity-debugger" in client.get("/").text


def test_customers_and_unknown():
    assert [c["id"] for c in client.get("/api/customers").json()] == ["harbor", "alder", "kestrel"]
    assert client.post("/api/analyze", json={"customer": "nope"}).status_code == 404
    assert client.get("/api/customers/nope").status_code == 404


def test_analyze_each_customer():
    h = client.post("/api/analyze", json={"customer": "harbor"}).json()
    assert h["status"] == "ready" and h["kind"] == "firewall change" and h["explain"]["source"].startswith("offline")
    a = client.post("/api/analyze", json={"customer": "alder"}).json()
    assert a["status"] == "ready" and a["kind"] == "access grant"
    k = client.post("/api/analyze", json={"customer": "kestrel"}).json()
    assert k["status"] == "blocked" and k["kind"] == "engineering handoff"
    k2 = client.post("/api/analyze", json={"customer": "kestrel", "followup": True}).json()
    assert k2["status"] == "ready" and k2["followup_note"]["id"] == "n4"


def test_validate_grant_endpoint():
    bad = client.post("/api/validate-grant", json={"customer": "alder", "grant": {"src": ["*"], "dst": ["tag:db"], "ports": [5432]}}).json()
    assert bad["ready"] is False
    assert client.post("/api/validate-grant", json={"customer": "harbor", "grant": {}}).status_code == 400


def test_diagnose_pasted_log():
    d = client.post("/api/diagnose", json={"log": "2026-12-01T10:00:00Z a dns: NXDOMAIN x"}).json()
    assert d["cause"] == "dns" and d["model_theory"] is None
    assert client.post("/api/diagnose", json={"log": "something odd"}).json()["cause"] == "inconclusive"


def test_eval_gate():
    e = client.get("/api/eval").json()
    assert e["gate_pass"] is True and e["validators"]["false_ready"] == 0
    assert [w["case"] for w in e["classification"]["wrong"]] == ["miss: paraphrased DNS", "miss: paraphrased ACL"]


def test_llm_flag_without_gateway_stays_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    a = client.post("/api/analyze", json={"customer": "alder", "use_llm": True}).json()
    assert a["explain"]["source"].startswith("offline")
