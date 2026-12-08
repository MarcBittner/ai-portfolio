from fastapi.testclient import TestClient

from payapp.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json() == {"status": "ok"}
    assert "Pay application" in c.get("/").text


def test_reconcile_and_gate():
    sc = c.get("/api/scenarios").json()["scenarios"]
    doc = next(s for s in sc if s["id"] == "billing")["text"]
    r = c.post("/api/reconcile", json={"text": doc, "use_model": False}).json()
    assert r["decision"] == "hold" and r["summary"]["by"] == "template"
    bad = c.post("/api/decide", json={"id": r["id"], "action": "release"})
    assert bad.status_code == 409
    ok = c.post("/api/decide", json={"id": r["id"], "action": "release",
                                     "reason": "Owner approved partial pay in writing"})
    assert ok.status_code == 200 and ok.json()["entry"]["override"] is True
    assert c.post("/api/decide", json={"id": r["id"], "action": "release",
                                       "reason": "Owner approved partial pay in writing"}).status_code == 409


def test_clean_releases_without_reason():
    doc = c.get("/api/scenarios").json()["scenarios"][0]["text"]
    r = c.post("/api/reconcile", json={"text": doc, "use_model": False}).json()
    assert r["decision"] == "approve"
    assert c.post("/api/decide", json={"id": r["id"], "action": "release"}).status_code == 200


def test_unreadable_document_is_422():
    assert c.post("/api/reconcile", json={"text": "nope", "use_model": False}).status_code == 422


def test_eval_endpoint():
    assert c.get("/api/eval").json()["passed"] is True
    assert c.get("/api/eval?disable=OVERBILL").json()["passed"] is False
