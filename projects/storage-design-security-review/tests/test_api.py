from fastapi.testclient import TestClient

from storage_review import llm
from storage_review.api import app

client = TestClient(app)


def test_health_index_samples():
    assert client.get("/health").json()["ok"] is True
    assert "storage-design-security-review" in client.get("/").text
    assert len(client.get("/api/samples").json()) == 3


def test_review_and_limits():
    d = client.post("/api/review", json={"doc": "Anyone can upload a file."}).json()
    assert "WRITE-AUTH" in d["flaws"] and d["suggestions"] is None
    assert client.post("/api/review", json={"doc": ""}).status_code == 422
    assert client.post("/api/review", json={"doc": "a" * 9000}).status_code == 422


def test_suggestions_never_change_the_verdict(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("1 | Uploads may carry malware to readers.", "fallback", "small model"))
    plain = client.post("/api/review", json={"doc": "Anyone can upload a file."}).json()
    d = client.post("/api/review", json={"doc": "Anyone can upload a file.", "use_llm": True}).json()
    assert d["verdict"] == plain["verdict"] and d["suggestions"]["items"][0]["line"] == 1


def test_limit_reached(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def boom(*a, **k):
        raise llm.LimitReached

    monkeypatch.setattr(llm, "chat", boom)
    d = client.post("/api/review", json={"doc": "Anyone can upload.", "use_llm": True}).json()
    assert "limit" in d["suggestions"]["source"]
