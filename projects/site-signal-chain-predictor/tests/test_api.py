import pytest
from fastapi.testclient import TestClient

from signalchain.api import app

client = TestClient(app)
SITE = "/api/sites/quarry"


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    client.post("/api/reset")


def connect():
    return client.post(f"{SITE}/connect").json()


def test_raw_records_carry_no_verdict():
    body = client.get(SITE).json()
    assert len(body["records"]) == 9 and "score" not in body


def test_the_chain_breaks_and_recovers():
    first = connect()
    assert first["band"] == "Pursue" and first["previous_score"] is None
    broken = client.post(f"{SITE}/next-week").json()
    assert broken["band"] == "Watch" and broken["previous_score"] == first["score"]
    assert "[R10]" not in client.post(f"{SITE}/brief").json()["text"]
    back = client.post(f"{SITE}/next-week").json()
    assert back["band"] == "Pursue" and back["score"] > first["score"]
    note = next(r for r in back["records"] if r["note_reading"])
    assert note["kind"] == "preapplication"
    assert client.post(f"{SITE}/next-week").status_code == 409
    client.post("/api/reset")
    assert connect()["score"] == first["score"]


def test_the_brief_leaves_out_private_events_and_the_check_catches_them():
    brief = client.post(f"{SITE}/brief").json()
    assert brief["problems"] == [] and "[R" in brief["text"]
    assert "divorc" not in brief["text"].lower() and "probate" not in brief["text"].lower()
    for edited, ok in [(brief["text"], True), (brief["text"] + " The owners are divorcing.", False)]:
        got = client.post(f"{SITE}/check", json={"text": edited}).json()
        assert (got["problems"] == []) is ok


def test_every_site_has_a_brief_or_says_why_not():
    for s in client.get("/api/sites").json():
        connected = client.post(f"/api/sites/{s['id']}/connect").json()
        r = client.post(f"/api/sites/{s['id']}/brief")
        if connected["band"] == "Leave":
            assert r.status_code == 409
        else:
            assert r.json()["problems"] == []


def test_errors_and_health():
    assert client.get("/health").status_code == 200
    assert client.get("/api/sites/nowhere").status_code == 404
    assert client.post(f"{SITE}/check", json={"text": ""}).status_code == 422
