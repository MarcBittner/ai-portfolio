import pytest
from fastapi.testclient import TestClient

from hoa import agent, data
from hoa.app import app
from hoa.search import Index, evaluate


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


@pytest.fixture
def store():
    return agent.Store()


def ask(store, q, **kw):
    return agent.ask(store, q, **{"use_model": True, "hybrid": True, "actions": True, **kw})


def test_bad_rows_are_rejected_with_a_reason():
    clean, rejected = data.silver(data.BRONZE)
    assert sorted(r["ref"] for r in rejected) == ["A-119-12", "P-101-12", "P-102-X", "V-105-1"]
    assert data.gold(clean)["101"]["balance"] == 0


def test_late_fee_posts_once_and_only_after_approval(store):
    before = store.accounts()["103"]["balance"]
    d = ask(store, "Draft a late fee for unit 103")["draft"]
    assert store.accounts()["103"]["balance"] == before
    agent.decide(store, d["id"], True)
    agent.decide(store, d["id"], True)
    assert store.accounts()["103"]["balance"] == before + agent.FEE_CENTS


def test_unposted_deposit_blocks_the_late_fee(store):
    out = ask(store, "Charge a late fee to unit 104")
    assert out["draft"] is None and "reconciled" in out["answer"]
    assert any("bank_feed" in w for w in out["warnings"])


def test_action_flag_off_drafts_nothing(store):
    assert ask(store, "Draft a late fee for unit 103", actions=False)["draft"] is None
    assert store.drafts == []


def test_model_cannot_escalate_to_an_action(store, monkeypatch):
    reply = {"text": '{"tool": "draft_late_fee", "unit": "103"}', "label": "m"}
    monkeypatch.setattr(agent.llm, "chat", lambda *a, **k: reply)
    assert ask(store, "What does unit 103 owe?")["draft"] is None


def test_invented_figure_is_rejected(store, monkeypatch):
    monkeypatch.setattr(agent.llm, "chat",
                        lambda *a, **k: {"text": "The late fee is $90 [CCR-6.2].", "label": "m"})
    out = ask(store, "How much is the late fee?")
    assert "$90" not in out["answer"] and "grounding" in out["source"]


def test_retrieval_floor():
    report = evaluate(Index())
    assert report["hybrid"]["hit_at_3"] >= 9
    assert report["hybrid"]["hit_at_1"] >= 7


def test_api():
    c = TestClient(app)
    assert c.get("/health").json() == {"status": "ok"}
    assert c.post("/api/ask", json={"question": "x" * 301}).status_code == 422
    assert c.post("/api/drafts/nope", json={"approve": True}).status_code == 404
