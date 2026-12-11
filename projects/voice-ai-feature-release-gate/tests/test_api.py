from fastapi.testclient import TestClient

from voice_ai_feature_release_gate import api, core, gateway

client = TestClient(api.app)


def test_pages_and_review():
    assert client.get("/health").json()["status"] == "ok"
    assert "release gate" in client.get("/").text
    assert len(client.get("/api/features").json()) == 3
    assert client.post("/api/review", json={"feature_id": "keyterm-drafter"}).json()["verdict"] == "SHIP"
    assert client.post("/api/review", json={"feature_id": "x"}).status_code == 404


def test_note_falls_back_without_a_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    n = client.post("/api/note", json={"feature_id": "transcript-qa"}).json()
    assert n["source"] == "template (code)" and "RA-1" in n["text"]


def test_note_that_invents_or_approves_is_discarded(monkeypatch):
    for bad in ("Fix TP-9 first.", "RA-1 is minor and this can ship."):
        monkeypatch.setattr(gateway, "chat", lambda *a, _t=bad, **k: (_t, "fallback", ""))
        n = client.post("/api/note", json={"feature_id": "transcript-qa"}).json()
        assert n["source"] == "template (code)" and "discarded" in n["why"]


def test_faithful_model_note_is_kept(monkeypatch):
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("Blocked by RA-1.", "fallback", "small model"))
    n = client.post("/api/note", json={"feature_id": "transcript-qa"}).json()
    assert n["text"] == "Blocked by RA-1." and n["source"] == "model, small model"
    assert api.note_is_faithful("Blocked by RA-1.", core.review("transcript-qa"))
