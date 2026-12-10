from fastapi.testclient import TestClient

from demurrage_audit.api import app

c = TestClient(app)


def test_guided_path(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    h = {"x-session": "walk"}
    assert c.get("/health").json()["ok"]
    assert "Freight invoice auditor" in c.get("/").text
    notices = c.get("/api/state").json()["notices"]
    assert c.post("/api/audit", headers=h).json()["totals"]["dispute"] == 3640
    assert c.post("/api/notice/read", json={"text": notices["congestion"]}, headers=h).json()["proposal"]
    assert c.post("/api/notice/apply", json={"approver": "R"}, headers=h).json()["after"] == 4240
    assert c.post("/api/dispute/draft", headers=h).json()["checks_passed"]
    assert c.post("/api/dispute/send", json={"approver": ""}, headers=h).status_code == 403
    assert c.post("/api/dispute/send", json={"approver": "R"}, headers=h).json()["simulated"]
    assert c.get("/api/eval").json()["passed"]
    assert c.get("/api/log", headers=h).json()["chain_ok"]


def test_sessions_do_not_share_state(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    c.post("/api/notice/read", json={"text": "No empty return appointments on November 11, 2026."}, headers={"x-session": "a"})
    assert c.post("/api/notice/apply", json={"approver": "R"}, headers={"x-session": "b"}).status_code == 409
