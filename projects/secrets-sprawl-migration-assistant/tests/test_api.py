from fastapi.testclient import TestClient

from sprawl.api import app
from sprawl.data import PGS, v

client = TestClient(app)


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "secrets-sprawl-migration-assistant" in client.get("/").text


def test_scan_never_returns_a_value():
    d = client.post("/api/scan", json={"customer": "alder"}).json()
    assert d["rotation_required"] >= 5 and all("value" not in s for s in d["secrets"])
    assert v("sk_", "live_", "51NfX8dQp3Lm7ZtYc2VwA9Rb") not in str(d)


def test_plan_ready_vs_blocked():
    ok = client.post("/api/plan", json={"customer": "alder"}).json()
    assert ok["status"] == "ready" and ok["artifact"]["rotation"]
    bad = client.post("/api/plan", json={"customer": "cinder"}).json()
    assert bad["status"] == "blocked" and bad["artifact"] is None and "identity_scope" in bad["validation"]["failing"]


def test_diagnose_recorded_and_pasted():
    d = client.post("/api/diagnose", json={"customer": "cinder"}).json()
    assert d["cause"] == "scope_missing" and d["explain"]["source"].startswith("offline")
    p = client.post("/api/diagnose", json={"customer": "cinder", "log": "2026-11-21T09:00:11Z GET /x 200 ok"}).json()
    assert p["cause"] == "healthy"


def test_paste_scan_masks():
    pw = v("Zq8", "LmV2xT7nKw4")
    r = client.post("/api/scan-text", json={"text": f"DATABASE_URL={PGS}a:{pw}@h/x\nTOKEN=${{TOKEN}}"}).json()
    assert len(r["findings"]) == 1 and pw not in str(r)


def test_unknown_customer_and_rollout_and_feedback_and_eval():
    assert client.post("/api/scan", json={"customer": "nope"}).status_code == 404
    assert client.post("/api/rollout", json={"customer": "brightwave"}).json()["regressions"]
    assert client.get("/api/feedback").json()["repeated"]
    e = client.get("/api/eval").json()
    assert e["gate_pass"] is True and e["validator"]["false_ready"] == 0


def test_llm_flag_without_gateway_stays_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    f = client.post("/api/friction", json={"customer": "alder", "use_llm": True}).json()
    assert f["model"]["source"].startswith("offline") and f["items"]
