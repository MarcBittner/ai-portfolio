import pytest
from fastapi.testclient import TestClient

from siblinghunt.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client.post("/api/reset")


def test_guided_path_over_http():
    assert client.get("/health").status_code == 200
    r = client.post("/api/gate", json={"on": True})
    assert r.status_code == 409 and "misses 6" in r.json()["detail"]
    assert client.post("/api/widen").json()["score"]["caught"] == 7
    assert client.post("/api/fix").json()["score"]["open"] == 0
    assert client.post("/api/gate", json={"on": True}).json()["gate"] is True
    s = client.post("/api/pulls/2297/safe-read").json()
    assert {p["number"]: p["verdict"] for p in s["pulls"]} == {2291: "can merge", 2294: "blocked", 2297: "can merge"}
    assert client.post("/api/reset").json()["score"] == {"known": 7, "caught": 1, "open": 7}


def test_bad_input():
    assert client.put("/api/rule", json={"on": ["nonsense"]}).status_code == 422
    assert client.post("/api/tools/none/fix").status_code == 404
    assert client.post("/api/pulls/1/safe-read").status_code == 404
