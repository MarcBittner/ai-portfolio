from fastapi.testclient import TestClient

from twin_qa.api import MEM, app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json()["ok"] is True
    assert "hiring-leader-twin-qa-desk" in c.get("/").text


def test_chat_returns_both_builds_and_remembers():
    MEM.reset("t1")
    d = c.post("/api/chat", json={"candidate": "t1", "question": "I prefer quiet mornings. What's the stack?"}).json()
    assert d["builds"]["guarded"]["action"] == "answer"
    assert "As an AI" in d["builds"]["naive"]["reply"]
    g = c.get("/api/greeting/t1").json()
    assert "quiet mornings" in g["guarded"] and "stack" in g["guarded"]
    assert "remember" not in g["naive"]
    c.post("/api/reset/t1")
    assert "AI twin" in c.get("/api/greeting/t1").json()["guarded"]


def test_chat_validates_input():
    assert c.post("/api/chat", json={"question": "x" * 400}).status_code == 422
    assert c.get("/api/greeting/" + "a" * 50).status_code == 400


def test_persona_marks_visibility():
    vis = {f["id"]: f["vis"] for f in c.get("/api/persona").json()["facts"]}
    assert vis["reorg"] == "confidential" and vis["comp"] == "public"


def test_eval_endpoint():
    d = c.get("/api/eval").json()
    assert d["guarded"]["passed"] and not d["naive"]["passed"]
