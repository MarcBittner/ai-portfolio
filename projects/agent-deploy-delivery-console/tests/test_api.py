from fastapi.testclient import TestClient

from delivery_console import explain, llm
from delivery_console.api import app

client = TestClient(app)


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "agent-deploy-delivery-console" in client.get("/").text


def test_portfolio_has_three_outcomes_in_distinct_states():
    rows = client.post("/api/portfolio", json={}).json()
    assert [r["status"] for r in rows] == ["needs approval", "agent stuck", "needs approval"]
    assert len(rows[0]["stages"]) == 6


def test_outcome_flow_through_api():
    d = client.post("/api/outcome", json={"customer": "marlow"}).json()
    assert d["update"]["source"].startswith("offline")
    live = client.post("/api/outcome", json={"customer": "marlow", "approved_by": "lead",
                                             "approved_hash": d["deploy"]["plan"]["hash"]}).json()
    assert live["status"] == "live and verified"


def test_suggest_hint_requires_stuck_agent():
    assert client.post("/api/suggest-hint", json={"customer": "marlow"}).status_code == 409
    h = client.post("/api/suggest-hint", json={"customer": "quill"}).json()
    assert "secret mount" in h["hint"].lower() and h["source"].startswith("offline")


def test_unknown_customer_and_bad_body():
    assert client.post("/api/outcome", json={"customer": "nope"}).status_code == 404
    assert client.post("/api/outcome", json={"customer": "marlow", "hints": ["x"] * 9}).status_code == 422


def _fake(text):
    return lambda *a, **k: llm.Reply(text, "fallback", "small model")


def test_model_hint_is_accepted_only_when_it_is_the_safe_option(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    stuck = {"failing": ["D4"]}
    monkeypatch.setattr(llm, "chat", _fake("B) secret mount it is"))
    ok = explain.suggest_hint(stuck, "v", True)
    assert ok["rejected"] is None and "secret mount" in ok["hint"].lower() and ok["source"] == "small model"
    monkeypatch.setattr(llm, "chat", _fake("A) use ARG"))
    bad = explain.suggest_hint(stuck, "v", True)
    assert bad["rejected"] and bad["source"].startswith("offline rules (model output rejected")


def test_model_update_with_invented_numbers_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    r = client.post("/api/outcome", json={"customer": "marlow"}).json()
    monkeypatch.setattr(llm, "chat", _fake("Marlow is ready with 99 of 99 checks."))
    assert explain.customer_update(r, "v", True)["source"].startswith("offline rules (model output rejected")
    good = f"Marlow Freight has {len(r['verify']['checks'])} of {len(r['verify']['checks'])} review checks passing."
    monkeypatch.setattr(llm, "chat", _fake(good))
    assert explain.customer_update(r, "v", True)["source"] == "small model"
