import pytest
from fastapi.testclient import TestClient

from leverage_review import api, llm

c = TestClient(api.app)


def test_health():
    assert c.get("/health").json()["status"] == "ok"


def test_team_rows_and_total():
    d = c.get("/api/team").json()
    assert len(d["rows"]) == 7 and d["total"]["engineers_abstained"] == 2


def test_detail_and_404():
    assert c.get("/api/engineer/priya").json()["measure"]["verdict"] == "SAVES"
    assert c.get("/api/engineer/nobody").status_code == 404


def test_brief_without_gateway_is_rules(monkeypatch):
    monkeypatch.setattr(llm, "GATEWAY", "")
    r = c.post("/api/engineer/priya/brief", json={"model": True}).json()
    assert r["source"] == "rules" and "unavailable" in r["note"]


def test_too_little_never_calls_model(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("model called")

    monkeypatch.setattr(llm, "chat", boom)
    r = c.post("/api/engineer/theo/brief", json={"model": True}).json()
    assert r["source"] == "rules"
    assert c.get("/api/engineer/theo/attacks").status_code == 409


@pytest.mark.parametrize(
    "reply,source",
    [
        ('{"strength":"Saves 99% with the agent.","growth":"x","ask":"y"}', "rules"),
        ("not json", "rules"),
    ],
)
def test_bad_model_replies_fall_back(monkeypatch, reply, source):
    monkeypatch.setattr(llm, "chat", lambda p, v="": (reply, "fallback", "Qwen"))
    r = c.post("/api/engineer/priya/brief", json={"model": True}).json()
    assert r["source"] == source and r["brief"]["strength"]


def test_good_model_reply_is_labelled(monkeypatch):
    rules = c.get("/api/engineer/priya").json()["brief"]
    import json

    monkeypatch.setattr(
        llm,
        "chat",
        lambda p, v="": (
            json.dumps({k: rules[k] for k in ("strength", "growth", "ask")}),
            "fallback",
            "Qwen",
        ),
    )
    r = c.post("/api/engineer/priya/brief", json={"model": True}).json()
    assert r["source"] == "model" and r["tier"] == "fallback" and r["label"] == "Qwen"


def test_eval_endpoint():
    assert c.get("/api/eval").json()["pass"]


def test_index():
    assert "team-agent-leverage-review" in c.get("/").text
