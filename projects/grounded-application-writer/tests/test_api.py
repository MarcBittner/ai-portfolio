from fastapi.testclient import TestClient

from appwriter.api import app

c = TestClient(app)


def test_health():
    assert c.get("/health").json()["status"] == "ok"


def test_index_and_config():
    assert "Grounded application writer" in c.get("/").text
    cfg = c.get("/api/config").json()
    assert set(cfg["jobs"]) == {"founding", "llm", "reliability"} and cfg["credits"] == 30


def test_draft_cover_offline():
    d = c.post("/api/draft", json={"job_id": "reliability", "engine": "offline"}).json()
    assert d["kept"] and all(s["ok"] for s in d["kept"]) and d["gaps"] == ["Administer Kubernetes clusters"]
    assert d["cost"] == 0 and d["credits"] == 30


def test_draft_answer_and_free_text_posting():
    d = c.post("/api/draft", json={"kind": "answer", "question": "How do you keep AI-written text honest about a person's experience?"}).json()
    assert d["kept"]
    d = c.post("/api/draft", json={"posting": "* Cut cloud spend on model APIs\n* Fly jets"}).json()
    assert len(d["matches"]) == 2 and d["gaps"]


def test_abstains_on_unsupported_question():
    d = c.post("/api/draft", json={"kind": "answer", "question": "zzz qqq www"}).json()
    assert d["abstained"] and d["kept"] == []


def test_check_endpoint():
    d = c.post("/api/check", json={"text": "I cut API spend by 52%. [F4]\nI added an LLM gateway across three providers. [F4]"}).json()
    assert [v["ok"] for v in d["verdicts"]] == [False, True]


def test_eval_and_validation():
    assert c.get("/api/eval").json()["variants"]["full"]["passes_gate"]
    assert c.post("/api/draft", json={"engine": "gpt"}).status_code == 422
    assert c.get("/api/ledger").json()["credits"] == 30
