from fastapi.testclient import TestClient

from alarmdesk import llm
from alarmdesk.api import SESSIONS, app

c = TestClient(app)
H = {"x-session": "t1"}


def setup_function():
    SESSIONS.clear()


def _replay(headers=H):
    lines = c.get("/api/feed").json()["lines"]
    return c.post("/api/replay", json={"lines": lines}, headers=headers).json()


def test_health_and_replay():
    assert c.get("/health").json()["ok"]
    d = _replay()
    assert d["queue"]["duplicates"] > 0 and len(d["queue"]["dead_letter"]) == 2
    assert d["incidents"] == 9 and d["new_tickets"] == 9 and d["audit_ok"]
    assert _replay()["new_tickets"] == 0


def test_sessions_are_isolated():
    _replay()
    assert c.get("/api/tickets", headers={"x-session": "other"}).json()["tickets"] == []


def test_actions_and_clock():
    d = _replay()
    tid = d["tickets"][0]["id"]
    assert c.post(f"/api/tickets/{tid}/action", json={"action": "ack"}, headers=H).json()["state"] == "acknowledged"
    assert c.post(f"/api/tickets/{tid}/action", json={"action": "ack"}, headers=H).status_code == 409
    assert c.post("/api/tickets/T-9999/action", json={"action": "ack"}, headers=H).status_code == 404
    esc = c.post("/api/clock", json={"minutes": 30}, headers=H).json()["escalations"]
    assert tid not in {e["ticket"] for e in esc} and esc


def test_draft_offline_and_with_model(monkeypatch):
    d = _replay()
    t = next(t for t in d["tickets"] if t["incident"]["key"] == "iad1|ups-a|on_battery")
    out = c.post(f"/api/tickets/{t['id']}/draft", json={"use_llm": True}, headers=H).json()
    assert "offline" in out["source"] and "ups-a" in out["body"]
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    at = t["incident"]["root"]["t"]
    ok = f"iad1 ups-a is on battery since 02:00:{at:02d} with 4 dependent alarms; P1, facilities."
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(ok, "fallback", "small fallback model"))
    out = c.post(f"/api/tickets/{t['id']}/draft", json={"use_llm": True}, headers=H).json()
    assert out["body"].startswith(ok) and "Route: facilities" in out["body"] and "fallback" in out["source"]
    bad = "ups-a failed and pdu-c1 is overloaded 99 times."
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(bad, "free", "m"))
    out = c.post(f"/api/tickets/{t['id']}/draft", json={"use_llm": True}, headers=H).json()
    assert bad not in out["body"] and "rejected" in out["source"] and out["rejected"]


def test_eval_endpoint():
    assert c.get("/api/eval").json()["passed"]
