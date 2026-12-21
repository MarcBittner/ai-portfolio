from fastapi.testclient import TestClient

from valpipe import llm
from valpipe.api import app

c = TestClient(app)


def test_pages_and_health():
    assert c.get("/health").json()["status"] == "ok"
    assert "valuation-feed-monitor" in c.get("/").text
    s = c.get("/api/scenarios").json()
    assert len(s["feeds"]) == 6 and len(s["candidates"]) == 3


def test_feed_without_gateway_is_labelled(monkeypatch):
    monkeypatch.setattr(llm, "GATEWAY", "")
    r = c.post("/api/feed", json={"id": "units", "model": True}).json()
    assert r["verdict"] == "HOLD" and r["source"] == "rules" and "unavailable" in r["status"]


def test_unknown_ids():
    assert c.post("/api/feed", json={"id": "x"}).status_code == 422
    assert c.post("/api/promote", json={"id": "x"}).status_code == 422


def test_model_note_with_invented_number_is_rejected(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("BLOCK: accuracy fell 77 points.", "fallback", "stub"))
    r = c.post("/api/promote", json={"id": "leaky", "model": True}).json()
    assert r["source"] == "rules" and r["rejected"]


def test_model_note_saying_wrong_verdict_is_rejected(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: ("PROMOTE it, all fine.", "fallback", "stub"))
    r = c.post("/api/promote", json={"id": "leaky", "model": True}).json()
    assert r["rejected"] and "promote" in r["rejected"][0]
