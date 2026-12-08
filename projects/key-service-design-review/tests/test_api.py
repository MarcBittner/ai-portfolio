from fastapi.testclient import TestClient

from key_review import llm
from key_review.api import app

client = TestClient(app)


def test_health_and_index():
    assert client.get("/health").json()["ok"] is True
    assert "key-service-design-review" in client.get("/").text


def test_review_offline_labels_source():
    d = client.post("/api/review", json={"rfc": "tx-signer-v2"}).json()
    assert d["verdict"] == "HOLD" and "offline" in d["summary"]["source"]
    assert str(d["score"]) in d["summary"]["text"]


def test_unknown_404():
    assert client.post("/api/review", json={"rfc": "nope"}).status_code == 404


def test_eval_endpoint():
    assert client.get("/api/eval").json()["gate_passed"] is True


def test_model_summary_kept_only_if_it_states_verdict_and_score(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    score = client.post("/api/review", json={"rfc": "tx-signer-v2"}).json()["score"]

    def good(*a, **k):
        return llm.Reply(f"HOLD. Score {score}/100; fix key export first.", "fallback", "small model")

    monkeypatch.setattr(llm, "chat", good)
    d = client.post("/api/review", json={"rfc": "tx-signer-v2", "use_llm": True}).json()
    assert d["summary"]["source"] == "small model" and d["summary"]["text"].startswith("HOLD")

    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Looks fine, approve.", "fallback", "small model"))
    d = client.post("/api/review", json={"rfc": "tx-signer-v2", "use_llm": True}).json()
    assert "rejected" in d["summary"]["source"] and d["summary"]["text"].startswith("HOLD")


def test_limit_reached_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def boom(*a, **k):
        raise llm.LimitReached

    monkeypatch.setattr(llm, "chat", boom)
    d = client.post("/api/review", json={"rfc": "enclave-signer", "use_llm": True}).json()
    assert "limit" in d["summary"]["source"]
