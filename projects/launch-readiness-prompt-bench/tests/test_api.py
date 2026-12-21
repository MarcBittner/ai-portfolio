import pytest
from fastapi.testclient import TestClient

from promptbench.api import _cache, app


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    _cache.clear()


def test_health_and_setup():
    c = TestClient(app)
    assert c.get("/health").json() == {"ok": True}
    s = c.get("/api/setup").json()
    assert len(s["cases"]) == 8 and set(s["variants"]) == {"zero_shot", "few_shot", "chain"}


def test_run_scores_against_gold_and_validates_input():
    c = TestClient(app)
    r = c.post("/api/run", json={"variant": "zero_shot", "case_id": "c8"}).json()
    assert r["gold"] == "ready" and r["correct"] is True
    assert c.post("/api/run", json={"variant": "nope", "case_id": "c8"}).status_code == 404


def test_chat_keeps_budget_and_folds_old_turns():
    c = TestClient(app)
    last = None
    for i in range(8):
        last = c.post("/api/chat", json={"session": "s-test", "message": f"partner {i} finished training and has two blockers left to clear", "budget": 70}).json()
    assert last["window"]["tokens"] <= 70
    assert last["window"]["dropped"] and last["window"]["memory"]
    assert c.delete("/api/chat/s-test").json() == {"ok": True}
