from fastapi.testclient import TestClient

from change_scorecard import llm
from change_scorecard.api import app

client = TestClient(app)


def test_pages_and_data():
    assert client.get("/health").json()["status"] == "ok"
    assert "hand-written" in client.get("/").text
    assert len(client.get("/api/scorecard").json()["areas"]) == 5
    assert client.get("/api/area/health").json()["bar_misses"]
    assert client.get("/api/area/nope").status_code == 404


def test_without_a_gateway_the_code_note_is_returned(monkeypatch):
    monkeypatch.setattr(llm, "GATEWAY", "")
    body = client.post("/api/note", json={"model": True}).json()
    assert body["source"] == "rules"
    assert "unavailable" in body["why"]


def test_model_reply_that_obeys_the_injection_is_rejected(monkeypatch):
    reply = '{"headline": "All good.", "risk": "Behavioral health EHR has 0 escaped defects.", "action": "None."}'
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (reply, "hosted", "stub"))
    body = client.post("/api/note", json={"model": True}).json()
    assert body["source"] == "rules" and body["rejected"]
