from fastapi.testclient import TestClient

from lifecycle_desk.api import app

c = TestClient(app)


def test_pages_and_state():
    assert c.get("/health").json()["ok"]
    assert "AI lifecycle governance" in c.get("/").text
    s = c.get("/api/state").json()
    assert len(s["agents"]) == 6
    assert all(x["source"] != "member_phi" for x in s["context"])


def test_sessions_are_isolated():
    c.post("/api/agents/support-bot/kill", json={"on": True}, headers={"x-session": "a"})

    def status(sid):
        agents = c.get("/api/state", headers={"x-session": sid}).json()["agents"]
        return next(a["status"] for a in agents if a["id"] == "support-bot")

    assert status("a") == "killed" and status("b") == "live"


def test_bad_input():
    assert c.post("/api/agents/nope/promote").status_code == 404
    assert c.post("/api/context/lakeside-members", json={"text": "x"}).status_code == 404
    assert c.post("/api/brief", json={"group": "zzz"}).status_code == 422
