from fastapi.testclient import TestClient

from tsas import domain
from tsas.api import app

client = TestClient(app)


def test_pages_stats_and_eval():
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    assert len(client.get("/api/meta").json()["notes"]) == len(domain.NOTES)
    assert client.get("/api/eval").json()["gate"] == "pass"
    assert client.get("/api/stats").status_code == 200


def test_without_a_gateway_the_fallback_is_labelled(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = client.post("/api/screen", json={"text": domain.NOTES["clean"]["text"]}).json()
    assert r["error"] and r["source"] == "pattern extractor" and r["decision"] == "eligible"


def test_confirm_needs_a_person_and_never_enrols_an_ineligible_case():
    ok, bad = domain.NOTES["clean"]["text"], domain.NOTES["kidney"]["text"]
    assert client.post("/api/confirm", json={"text": ok, "action": "enroll"}).status_code == 403
    assert client.post("/api/confirm", json={"text": bad, "action": "enroll", "reviewer": "a"}).status_code == 409
    a = client.post("/api/confirm", json={"text": ok, "action": "enroll", "reviewer": "a"}).json()["audit"]
    b = client.post("/api/confirm", json={"text": bad, "action": "hold", "reviewer": "a"}).json()["audit"]
    assert b["prev"] == a["hash"]
