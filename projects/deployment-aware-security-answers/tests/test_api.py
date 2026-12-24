import pytest
from fastapi.testclient import TestClient

from answerdesk.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client.post("/api/reset")


def test_refusal_reaches_the_reader_with_its_reason():
    r = client.post("/api/customers/harrow/send")
    assert r.status_code == 409 and "8 drafts" in r.json()["detail"]


def test_unknown_names_and_values():
    assert client.get("/api/desk?customer=nobody").status_code == 404
    assert client.post("/api/customers/harrow/fix?topic=nothing").status_code == 404
    assert client.post("/api/customers/harrow/move", json={"model": "moon"}).status_code == 422
    assert client.post("/api/customers/harrow/rule", json={"rule": "no_access", "on": True}).status_code == 404
    assert client.post("/api/requests/999/first").status_code == 404


def test_note_needs_a_reply_then_says_who_wrote_it():
    assert client.post("/api/customers/harrow/note", json={"audience": "CISO"}).status_code == 409
    client.post("/api/customers/harrow/fix")
    client.post("/api/customers/harrow/send")
    note = client.post("/api/customers/harrow/note", json={"audience": "CISO"}).json()
    assert note["source"] == "rules" and "Customer cloud" in note["text"]


def test_reset_brings_the_sample_back():
    client.post("/api/customers/harrow/fix")
    client.post("/api/reset")
    assert client.get("/api/desk?customer=harrow").json()["customer"]["blocked"] == 8
    assert client.get("/health").status_code == 200
