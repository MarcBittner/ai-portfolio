import pytest
from fastapi.testclient import TestClient

from csrcheck.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def test_the_guided_path():
    s = client.get("/api/sample").json()
    first = client.post("/api/check", json={"tables": s["tables"], "text": s["text"]}).json()
    assert first["count"]["wrong"] == 5
    fixed = client.post("/api/repair", json={"tables": s["tables"], "text": s["text"]}).json()["text"]
    assert client.post("/api/check", json={"tables": s["tables"], "text": fixed}).json()["count"] == {"ok": 9, "wrong": 0, "unclear": 1, "none": 0}
    assert client.post("/api/check", json={"tables": s["new_cut"], "text": fixed}).json()["count"]["wrong"] == 2
    again = client.post("/api/repair", json={"tables": s["new_cut"], "text": fixed}).json()["text"]
    assert client.post("/api/check", json={"tables": s["new_cut"], "text": again}).json()["count"]["wrong"] == 0


def test_refusals_are_plain_words():
    r = client.post("/api/check", json={"tables": "x", "text": "a"})
    assert r.status_code == 422
    assert r.json()["faults"]
    tables = client.get("/api/sample").json()["tables"]
    assert "8,000" in client.post("/api/check", json={"tables": tables, "text": "a" * 9000}).json()["detail"]
    assert "80 sentences" in client.post("/api/check", json={"tables": tables, "text": "A b. " * 100}).json()["detail"]
    assert client.post("/api/check", content=b"x" * 300_000).status_code == 413
    assert client.post("/api/check", content=b"{").status_code == 422
    assert client.post("/api/check", json={"tables": tables, "text": "", "alpha": 3}).status_code == 422


def test_health_and_headers():
    r = client.get("/health")
    assert r.json() == {"status": "ok"}
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert client.post("/api/trust", json={"tables": client.get("/api/sample").json()["tables"], "text": ""}).json()["cells"] == 0
