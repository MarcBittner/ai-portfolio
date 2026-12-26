import pytest
from fastapi.testclient import TestClient

from handoffdesk import main, reader


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    main.calls.clear()
    return TestClient(main.app)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_read(client):
    r = client.post("/api/read", json={"text": "Application\nTIV $4.2M"})
    assert r.status_code == 200 and r.json()["readings"][0]["value"] == 4_200_000


@pytest.mark.parametrize("text,says", [("", "Paste"), ("  \n ", "Paste"), ("x" * 12_001, "12,000"), ("hello", "None of the six facts")])
def test_bad_text_gets_a_plain_answer(client, text, says):
    r = client.post("/api/read", json={"text": text})
    assert r.status_code == 422 and says in r.json()["detail"]


def test_a_huge_body_is_refused_before_it_is_read(client):
    r = client.post("/api/read", json={"text": "x" * 200_000})
    assert r.status_code == 413 and "12,000" in r.json()["detail"]


def test_wrong_shape_gets_a_plain_answer(client):
    r = client.post("/api/read", json={"text": 5})
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_a_broken_character_does_not_break_the_answer(client):
    r = client.post("/api/read", content=b'{"text": "\\ud800 TIV $4.2M"}', headers={"content-type": "application/json"})
    assert r.status_code == 200 and r.json()["readings"][0]["value"] == 4_200_000


def test_the_model_is_not_called_without_end(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.test")
    asked = []
    monkeypatch.setattr(reader, "gateway", lambda *a: asked.append(1) or ('{"readings": []}', "m"))
    notes = [client.post("/api/read", json={"text": "TIV $4.2M"}).json()["reader"]["note"] for _ in range(main.CALLS_PER_MINUTE + 2)]
    assert len(asked) == main.CALLS_PER_MINUTE and "busy" in notes[-1]
