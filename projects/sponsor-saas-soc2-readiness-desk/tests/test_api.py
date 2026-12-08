from fastapi.testclient import TestClient

from srd.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json()["ok"] is True
    assert "enterprise-readiness desk" in c.get("/").text


def test_review_all_and_clean():
    d = c.post("/api/review", json={}).json()
    assert len(d["register"]) == 9 and d["register"][0]["id"] == "F-1"
    d = c.post("/api/review", json={"defects": []}).json()
    assert d["register"] == [] and d["readiness"]["passing"] == d["readiness"]["total"]


def test_bad_inputs():
    assert c.post("/api/review", json={"defects": ["x"]}).status_code == 422
    assert c.post("/api/review", json={"seed": 1}).status_code == 422
    assert c.post("/api/answer", json={}).status_code == 422
    assert c.post("/api/answer", json={"question_id": "Q99"}).status_code == 422


def test_answer_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = c.post("/api/answer", json={"question_id": "Q3"}).json()
    assert d["verdict"] == "No" and d["tier"] == "offline" and "CC7.2" in d["text"] and d["rejected"] == []
    d = c.post("/api/answer", json={"question_id": "Q3", "defects": []}).json()
    assert d["verdict"] == "Yes"


def test_free_text_abstains_without_control():
    d = c.post("/api/answer", json={"text": "What is your favourite colour?"}).json()
    assert d["verdict"] == "No evidence" and d["controls"] == []


def test_free_text_maps():
    d = c.post("/api/answer", json={"text": "Do you encrypt partner credentials?"}).json()
    assert d["controls"][0]["id"] == "CC6.7"


def test_eval_endpoint():
    assert c.get("/api/eval").json()["passes_gate"]
