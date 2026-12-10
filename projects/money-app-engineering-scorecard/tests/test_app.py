from fastapi.testclient import TestClient

from money_scorecard import gate, llm, teams
from money_scorecard.api import app

c = TestClient(app)


def statuses(growth):
    return {t["id"]: t["status"] for t in teams.scorecard(growth)["teams"]}


def test_scorecard_calls():
    assert statuses(1) == {"cards": "STABILIZE", "money": "ON TRACK",
                           "credit": "UNBLOCK DELIVERY", "mobile": "ON TRACK"}
    assert statuses(3)["money"] == "SCALE FIRST"
    assert c.get("/api/teams?growth=7").status_code == 422


def test_gate_rules():
    states = {x["id"]: gate.verdict(x, [])["state"] for x in gate.CHANGES}
    assert states == {"MM-101": "BLOCKED", "MM-102": "NEEDS APPROVAL", "MM-103": "BLOCKED",
                      "MM-104": "NEEDS APPROVAL", "MM-105": "BLOCKED"}


def test_approvals():
    url = "/api/changes/MM-102/gate"
    own = c.post(url, json={"approvals": ["Dana", "Ivy"]}).json()
    assert own["state"] == "NEEDS APPROVAL" and own["refused"]
    assert c.post(url, json={"approvals": ["Sam", "Ivy"]}).json()["state"] == "CLEARED"
    blocked = c.post("/api/changes/MM-101/gate", json={"approvals": ["Sam", "Ivy"]}).json()
    assert blocked["state"] == "BLOCKED"


def test_without_a_model_it_says_so(monkeypatch):
    monkeypatch.setattr(llm, "GATEWAY", "")
    assert not c.post("/api/changes/MM-104/model").json()["ran"]
    assert c.post("/api/note", json={}).json()["source"] == "code"


def test_model_output_is_checked(monkeypatch):
    reply = '{"findings":[{"line":3,"why":">= 0 pays everyone"},{"line":1,"why":"old line"}]}'
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (reply, "fallback", "stub"))
    r = c.post("/api/changes/MM-104/model").json()
    assert [f["line"] for f in r["findings"]] == [3] and r["rejected"]
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("We lost 4000 users.", "fallback", "stub"))
    assert c.post("/api/note", json={}).json()["source"] == "code"


def test_pages():
    assert c.get("/health").json()["status"] == "ok"
    assert "Money app engineering scorecard" in c.get("/").text
