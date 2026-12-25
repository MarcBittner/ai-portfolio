from fastapi.testclient import TestClient

from roadmap import engine, llm
from roadmap.api import CALLS, app

client = TestClient(app)


def post(**body):
    return client.post("/api/triage", json=body)


def test_identifiers_are_removed():
    safe, removed = engine.redact("Member Rosa Delgado, account 0099812345, rosa@example.com, 312-555-0147", "credit")
    assert not any(s in safe for s in ("Rosa", "0099812345", "@", "555"))
    assert len(removed) == 4


def test_articles_stay_with_their_client():
    assert "KB-301" in [h["id"] for h in engine.retrieve("teller core banking timeout", "credit")]
    assert "KB-301" not in [h["id"] for h in engine.retrieve("teller core banking timeout", "adviser")]


def test_security_access_and_p1_go_to_a_technician():
    for r in engine.pilot()["rows"]:
        if r["queue"] in engine.HUMAN_QUEUES or r["priority"] == "P1":
            assert r["action"] == "technician"


def test_no_article_goes_to_a_technician():
    assert engine.triage("The coffee machine is broken", "credit")["action"] == "technician"


def test_pilot_holds_and_lowers_the_triage_return():
    p = engine.pilot()
    assert p["verdict"].startswith("Hold")
    assumed, measured = (engine.roadmap(measured=m) for m in (False, True))
    assert measured["planned_value"] < assumed["planned_value"]


def test_healthcare_ticket_never_reaches_a_model(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: (_ for _ in ()).throw(AssertionError("sent")))
    r = post(client="clinic", text="Printer is offline", use_model=True).json()
    assert r["model"]["used"] is False


def test_model_disagreement_sends_to_a_technician_and_gets_redacted_text(monkeypatch):
    CALLS.clear()
    sent = []
    monkeypatch.setattr(llm, "chat", lambda system, prompt, *a, **k: sent.append(prompt) or {"text": "email", "label": "test", "model": "m"})
    r = post(client="credit", text="Tom Okafor: VPN drops when remote", use_model=True).json()
    assert r["action"] == "technician"
    assert "Okafor" not in sent[0]


def test_vague_model_reply_is_rejected(monkeypatch):
    CALLS.clear()
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "network or email", "label": "", "model": "m"})
    assert post(client="credit", text="VPN drops", use_model=True).json()["model"]["used"] is False


def test_bad_input():
    assert post(client="nobody", text="VPN drops").status_code == 422
    assert client.get("/api/roadmap?engineers=0").status_code == 422
