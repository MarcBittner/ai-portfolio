from fastapi.testclient import TestClient

from sdesk.api import app

c = TestClient(app)


def test_health_and_index():
    assert c.get("/health").json()["ok"] is True
    assert "Scoring pipeline diligence desk" in c.get("/").text


def test_review_all_defects():
    d = c.post("/api/review", json={}).json()
    assert d["fragile"]["ok"] is False and d["hardened"]["ok"] is True
    assert d["register"][0]["id"] == "F-1" and d["crashes"]


def test_review_clean():
    d = c.post("/api/review", json={"defects": []}).json()
    assert d["register"] == [] and d["fragile"]["rank_corr_vs_clean"] == 1.0


def test_bad_inputs():
    assert c.post("/api/review", json={"defects": ["x"]}).status_code == 422
    assert c.post("/api/review", json={"seed": 1}).status_code == 422


def test_brief_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = c.post("/api/brief", json={}).json()
    assert d["tier"] == "offline" and "F-1" in d["text"] and d["rejected"] == []


def test_eval_endpoint():
    assert c.get("/api/eval").json()["passes_gate"]
