from fastapi.testclient import TestClient

from agent_arch_review import api, llm
from agent_arch_review.api import app

client = TestClient(app)


def _reply(text, tier="fallback"):
    return llm.Reply(text, tier, "small fallback model")


def test_model_summary_kept_when_it_states_the_score(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: _reply("Readiness is 80 of 100; fix the eval gate first."))
    d = client.post("/api/analyze", json={"customer": "harborline", "use_llm": True}).json()
    assert d["summary"]["text"].startswith("Readiness is 80")
    assert d["summary"]["source"] == "small fallback model"


def test_model_summary_rejected_when_score_wrong(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: _reply("Readiness is 95 of 100."))
    d = client.post("/api/analyze", json={"customer": "harborline", "use_llm": True}).json()
    assert "80/100" in d["summary"]["text"] and "rejected" in d["summary"]["source"]


def test_limit_reached_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def boom(*a, **k):
        raise llm.LimitReached

    monkeypatch.setattr(api.llm, "chat", boom)
    d = client.post("/api/analyze", json={"customer": "harborline", "use_llm": True}).json()
    assert "limit" in d["summary"]["source"]
