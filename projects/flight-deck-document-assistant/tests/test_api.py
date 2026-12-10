import pytest
from fastapi.testclient import TestClient

from flightdocs import budget
from flightdocs.api import app

c = TestClient(app)


@pytest.fixture(autouse=True)
def fresh_budget():
    budget.BUDGET.reset()


def test_health_and_info():
    assert c.get("/health").json() == {"status": "ok"}
    info = c.get("/api/info").json()
    assert info["golden"] == {"answerable": 24, "unanswerable": 4}
    assert len(info["docs"]) == 4


def test_ask_cites_document_revision_and_page():
    r = c.post("/api/ask", json={"question": "What do I do if hydraulic pressure is low?"}).json()
    assert r["citations"][0]["id"] == "QRH-1.1" and r["warnings"]
    assert "Rev 14, p.12" in r["citations"][0]["cite"]
    assert c.post("/api/ask", json={"question": "hello there", "chunker": "x"}).status_code == 422
    assert c.post("/api/ask", json={"question": "hi"}).status_code == 422


def test_model_off_when_no_gateway_spends_nothing(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = c.post("/api/ask", json={"question": "crosswind limit on a wet runway", "use_model": True}).json()
    assert "unavailable" in r["source"]
    assert c.get("/api/budget").json()["used"] == 0


def test_replay_raises_warning_then_stop_then_reset():
    seen = []
    for _ in range(20):
        s = c.post("/api/budget/replay", json={"questions": 1}).json()
        seen.append(s["status"])
        if s["status"] == "stopped":
            break
    assert "warning" in seen and seen[-1] == "stopped"
    assert [a["level"] for a in s["alarms"]] == ["warn", "stop"]
    assert s["used"] <= s["limit"]
    assert c.post("/api/budget/reset").json()["used"] == 0


def test_replay_is_bounded():
    assert c.post("/api/budget/replay", json={"questions": 1000}).status_code == 422


def test_eval_endpoint_and_page():
    assert c.get("/api/eval").json()["gate_failures"] == []
    assert "flight deck" in c.get("/").text.lower()
