from fastapi.testclient import TestClient

from ptk import llm
from ptk.api import app

client = TestClient(app)


def _fake(text):
    return lambda *a, **k: llm.Reply(text, "free", "model-x")


def test_health_page_scenarios():
    assert client.get("/health").json()["ok"] is True
    assert "perf-test-self-service-kit" in client.get("/").text
    assert len(client.get("/api/scenarios").json()) == 5


def test_analyze_offline_label():
    r = client.post("/api/analyze", json={"scenario": "quiet-regression"}).json()
    assert r["analysis"]["verdict"] == "fail" and r["source"].startswith("offline rules")
    assert "threshold-only check would have said PASS" in r["note"]
    assert client.post("/api/analyze", json={"scenario": "nope"}).status_code == 404


def test_analyze_model_text_kept_only_if_numbers_match(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    p95 = client.post("/api/analyze", json={"scenario": "clean"}).json()["run"]["candidate"]["p95_ms"]
    monkeypatch.setattr(llm, "chat", _fake(f"package-registry-api is steady at p95 {p95}."))
    r = client.post("/api/analyze", json={"scenario": "clean", "use_llm": True}).json()
    assert r["source"] == "model-x"
    monkeypatch.setattr(llm, "chat", _fake("package-registry-api improved by 77 percent."))
    r = client.post("/api/analyze", json={"scenario": "clean", "use_llm": True}).json()
    assert "rejected" in r["source"]


def test_model_text_with_wrong_direction_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    r = client.post("/api/analyze", json={"scenario": "quiet-regression"}).json()
    p95 = r["run"]["candidate"]["p95_ms"]
    monkeypatch.setattr(llm, "chat", _fake(f"code-search-service improved, p95 is now {p95}."))
    r = client.post("/api/analyze", json={"scenario": "quiet-regression", "use_llm": True}).json()
    assert "rejected" in r["source"]


def test_generate_ok_and_incomplete():
    sample = client.get("/api/sample").json()["text"]
    r = client.post("/api/generate", json={"text": sample}).json()
    assert r["errors"] == [] and "export const options" in r["script"]
    bad = client.post("/api/generate", json={"text": "Our billing service is slow and needs a test."}).json()
    assert bad["errors"] and "script" not in bad


def test_ask_cites_and_limit(monkeypatch):
    r = client.post("/api/ask", json={"question": "what do I do when my results are noisy"}).json()
    assert r["sections"][0]["id"] == "PR-4"
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")

    def boom(*a, **k):
        raise llm.LimitReached

    monkeypatch.setattr(llm, "chat", boom)
    r = client.post("/api/ask", json={"question": "what do I do when my results are noisy", "use_llm": True}).json()
    assert "limit" in r["source"]


def test_eval_endpoint():
    assert client.get("/api/eval").json()["gate"]["passed"] is True
