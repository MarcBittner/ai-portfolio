from fastapi.testclient import TestClient

from agent_pipeline import api, llm
from agent_pipeline.api import app

client = TestClient(app)
R = "reference-agent-service"


def _reply(text):
    return llm.Reply(text, "fallback", "small fallback model")


def _analyze(sid):
    return client.post("/api/analyze", json={"repo": R, "use_llm": True}, headers={"x-session": sid}).json()


def test_model_summary_kept_when_it_states_the_score(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: _reply("Score 52/100; fix AUTH-ALG first."))
    d = _analyze("l1")
    assert d["summary"]["model"] == {"text": "Score 52/100; fix AUTH-ALG first.", "source": "small fallback model"}
    assert d["summary"]["text"].startswith("Score 52/100 with 5 failing")


def test_model_summary_rejected_when_score_wrong(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: _reply("Score 90/100; fix AUTH-ALG first."))
    d = _analyze("l2")
    assert d["summary"]["model"] is None and "52/100" in d["summary"]["text"] and "rejected" in d["summary"]["source"]


def test_proposal_text_must_state_the_blast_number(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: _reply("MOD-IAM now names two actions; blast radius is 3 of 12."))
    p = client.post("/api/propose", json={"repo": R, "check": "MOD-IAM", "use_llm": True}, headers={"x-session": "l3"}).json()
    assert p["text"]["model"]["text"].startswith("MOD-IAM now") and p["text"]["model"]["source"] == "small fallback model"
    monkeypatch.setattr(llm, "chat", lambda *a, **k: _reply("Blast radius is 3 of 12."))
    p = client.post("/api/propose", json={"repo": R, "check": "MOD-IAM", "use_llm": True}, headers={"x-session": "l3"}).json()
    assert "3 of 12" in p["text"]["text"] and p["text"]["model"] is None and "rejected" in p["text"]["source"]


def test_limit_reached_and_no_gateway(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def boom(*a, **k):
        raise llm.LimitReached

    monkeypatch.setattr(api.llm, "chat", boom)
    assert "limit" in _analyze("l4")["summary"]["source"]
    monkeypatch.delenv("LLM_GATEWAY_URL")
    assert "no model gateway" in _analyze("l5")["summary"]["source"]


def test_summary_without_the_check_id_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: _reply("Score 52/100; use direct credentials."))
    d = _analyze("l6")
    assert d["summary"]["model"] is None and "rejected" in d["summary"]["source"] and "AUTH-ALG" in d["summary"]["text"]
