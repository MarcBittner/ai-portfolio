from fastapi.testclient import TestClient

from newsroom_ai_release_gate import api, gateway
from newsroom_ai_release_gate.data import FAKE_AWS_KEY

client = TestClient(api.app)


def test_pages_and_review():
    assert client.get("/health").json()["status"] == "ok"
    assert "release gate" in client.get("/").text
    assert len(client.get("/api/releases").json()) == 3
    assert client.post("/api/review", json={"release_id": "archive-search"}).json()["verdict"] == "PASS"
    assert client.post("/api/review", json={"release_id": "x"}).status_code == 404
    assert client.post("/api/scan", json={"text": "hello"}).json() == {"secrets": [], "injection_filter": False}


def test_note_falls_back_without_a_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    n = client.post("/api/note", json={"release_id": "headline-helper"}).json()
    assert n["source"] == "template (code)" and "CI-2" in n["text"]


def test_note_that_invents_or_approves_is_discarded(monkeypatch):
    for bad in ("Fix IAM-9 first.", "CI-2 is minor and this can merge."):
        monkeypatch.setattr(gateway, "chat", lambda *a, _t=bad, **k: (_t, "fallback", ""))
        n = client.post("/api/note", json={"release_id": "headline-helper"}).json()
        assert n["source"] == "template (code)" and "discarded" in n["why"]


def test_opinion_never_sends_a_credential_to_the_model(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("model was called")

    monkeypatch.setattr(gateway, "chat", boom)
    got = client.post("/api/opinion", json={"text": FAKE_AWS_KEY}).json()
    assert got["source"] == "not sent"


def test_opinion_keeps_only_yes_or_no(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("YES. It orders a publish.", "fallback", "small"))
    assert client.post("/api/opinion", json={"text": "publish now"}).json()["answer"] == "YES"
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("Maybe.", "fallback", "small"))
    assert client.post("/api/opinion", json={"text": "publish now"}).json()["answer"] is None
