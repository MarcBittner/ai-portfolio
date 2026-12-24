from fastapi.testclient import TestClient

from readydesk.api import app


def test_visitors_do_not_share_state_and_packet_is_private():
    a, b = TestClient(app), TestClient(app)
    assert a.get("/health").json() == {"ok": True}
    before = b.get("/api/state").json()["summary"]["ready"]
    after = a.post("/api/action", json={"action": "require_mfa", "target": "u03"}).json()["summary"]["ready"]
    assert after == before + 1
    assert b.get("/api/state").json()["summary"]["ready"] == before
    packet = a.get("/api/packet")
    assert packet.headers["cache-control"] == "private, no-store"
    assert "auditor-packet.csv" in packet.headers["content-disposition"]


def test_errors_and_offline_draft(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c = TestClient(app)
    assert c.post("/api/action", json={"action": "collect", "target": "E12"}).status_code == 409
    assert c.post("/api/action", json={"action": "disable", "target": "nobody"}).status_code == 404
    assert c.post("/api/draft/R9").status_code == 404
    draft = c.post("/api/draft/R1").json()
    assert draft["source"] == "written by rules (no model answered)" and "gap" in draft["text"]
