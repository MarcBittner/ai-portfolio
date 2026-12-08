from fastapi.testclient import TestClient

from scoping.api import app

c = TestClient(app)


def test_health_and_page():
    assert c.get("/health").json() == {"ok": True, "llm_gateway": False}
    assert "ai-transformation-scoping-agent" in c.get("/").text


def test_analyze_then_prototype_ready_for_clean_customer():
    a = c.post("/api/analyze", json={"customer": "ridgeway"}).json()
    assert a["pick"] == "ap_inbox" and a["pick_differs"] and a["summary"]["source"].startswith("offline")
    p = c.post("/api/prototype", json={"customer": "ridgeway"}).json()
    assert p["status"] == "ready" and p["artifact"]["playbook"] and p["impact"]["hours_saved"] > 0 and p["diagnosis"] is None


def test_blocked_prototype_has_no_artifact_then_fix():
    p = c.post("/api/prototype", json={"customer": "pinecrest"}).json()
    assert p["status"] == "blocked" and p["artifact"] is None and p["impact"] is None
    assert p["diagnosis"]["source"] == "portal_v2"
    q = c.post("/api/prototype", json={"customer": "pinecrest", "apply_fix": True}).json()
    assert q["status"] == "ready" and q["before_fix"]["ready"] is False and q["artifact"]


def test_classify_routes_and_abstains():
    ok = c.post("/api/classify", json={"customer": "ridgeway", "text": "Statement of account for June: balance 100.00, 3 open items."}).json()
    assert ok["label"] == "statement" and ok["decision"] == "auto"
    odd = c.post("/api/classify", json={"customer": "pinecrest", "text": "REF 12345 CLS qkz AMT 100 FLG N"}).json()
    assert odd["decision"] == "person" and "known words" in odd["why"]


def test_unknown_customer_and_oversize_text():
    assert c.post("/api/analyze", json={"customer": "nope"}).status_code == 404
    assert c.post("/api/classify", json={"customer": "calder", "text": "x" * 3000}).status_code == 422


def test_eval_endpoint():
    assert c.get("/api/eval").json()["gate_pass"] is True
