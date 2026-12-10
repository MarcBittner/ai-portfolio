import pytest
from fastapi.testclient import TestClient

from fixqueue import llm
from fixqueue.api import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def post(path, **extra):
    return client.post(path, json={"session": "t", **extra})


def test_page_and_health():
    assert client.get("/health").status_code == 200
    assert "next five" in client.get("/").text.lower()


def test_approve_lowers_risk_and_logs():
    before = post("/api/reset").json()
    after = post("/api/approve", id="booking-alarm").json()
    assert after["totals"]["risk"] < before["totals"]["risk"]
    assert after["log"][0]["title"].startswith("Alert")
    assert post("/api/approve", id="booking-alarm").status_code == 409


def test_note_without_a_model_is_labelled():
    post("/api/reset")
    note = post("/api/note").json()
    assert note["tier"] == "offline" and "built-in" in note["label"]


def test_invented_number_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gateway.invalid")
    monkeypatch.setattr(llm, "_gateway", lambda *a: ("This saves $999999 a month.", "fallback", "small model"))
    note = llm.plan_note([{"title": "Expire old logs", "evidence": "Logs are kept forever."}], "Normal month")
    assert "rejected" in note.label and "999999" not in note.text


def test_bad_input():
    assert post("/api/state", season="winter").status_code == 404
    assert post("/api/cut", id="nope").status_code == 404
