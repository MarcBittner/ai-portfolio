from fastapi.testclient import TestClient

from payout_desk import llm
from payout_desk.api import STATE, app

c = TestClient(app)


def test_pages_and_health():
    assert c.get("/health").json()["status"] == "ok"
    assert "benefit-payout-run-desk" in c.get("/").text
    assert len(c.get("/api/recipients").json()["recipients"]) == 24


def test_reconcile_needs_a_run():
    STATE.clear()
    assert c.post("/api/reconcile", json={}).status_code == 409


def test_run_then_reconcile_without_gateway(monkeypatch):
    monkeypatch.setattr(llm, "GATEWAY", "")
    assert c.post("/api/run", json={"double_submit": True}).json()["summary"]["ledger_ok"]
    r = c.post("/api/reconcile", json={"file": "messy", "model": True}).json()
    assert len(r["breaks"]) == 4 and "unavailable" in r["status"]


def test_bad_model_note_rejected(monkeypatch):
    c.post("/api/run", json={})
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("Everything reconciles, PAY-999.", "fallback", "s"))
    r = c.post("/api/reconcile", json={"file": "messy", "model": True}).json()
    assert r["source"] == "rules" and r["rejected"]
