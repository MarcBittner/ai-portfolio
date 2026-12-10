from fastapi.testclient import TestClient

from intake import delivery, extract, gate, llm
from intake.api import app
from intake.documents import BY_ID, DOCUMENTS

client = TestClient(app)


def test_production_reader_matches_every_label():
    for doc in DOCUMENTS:
        assert extract.current(doc) == doc["truth"], doc["id"]


def test_filling_every_field_is_blocked_for_wrong_values():
    result = gate.judge("fill-every-field")
    assert not result["ships"]
    assert result["candidate"]["wrong"] == 5
    assert {r["got"] for r in result["regressions"]} >= {"642,000", "68,450.00"}


def test_short_context_is_blocked_for_misses_only():
    result = gate.judge("short-context")
    assert not result["ships"]
    assert result["candidate"]["wrong"] == 0
    assert result["candidate"]["missed"] > 0


def test_harmless_refactor_ships():
    assert gate.judge("line-anchored")["ships"]


def test_value_from_another_line_is_blocked():
    rows = extract.verify(BY_ID["appraisal-draft"], {"appraised_value": "642,000", "effective_date": "2026-11-18"})
    assert [r["status"] for r in rows] == ["blocked", "accepted"]


def test_scorecard_calls():
    calls = {r["id"]: r["verdict"] for r in delivery.scorecard()}
    assert calls == {"scoping": "roll out", "implementation": "fix before rollout", "testing": "roll out", "review": "keep measuring"}


def test_no_speed_gain_is_dropped():
    same = {"changes": 20, "median_cycle_days": 3, "incident_rate": 5.0}
    assert delivery.verdict(same, same)[0] == "drop"


def test_model_reply_is_verified_and_tier_labelled(monkeypatch):
    reply = {"text": '{"appraised_value": "642,000", "effective_date": "2026-11-18"}', "tier": "free", "model": "m"}
    monkeypatch.setattr(llm, "chat", lambda *a, **k: reply)
    body = client.post("/api/read", json={"document": "appraisal-draft", "use_model": True}).json()
    assert body["source"].startswith("model, tier 'free'")
    assert body["fields"][0]["status"] == "blocked"


def test_unusable_reply_falls_back_with_label(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {"text": "I cannot", "tier": "free", "model": "m"})
    body = client.post("/api/read", json={"document": "w2-clean", "use_model": True}).json()
    assert body["source"].startswith("rules")
    assert {f["status"] for f in body["fields"]} == {"accepted"}


def test_http_surface():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200
    assert client.post("/api/gate", json={"version": "nope"}).status_code == 404
    assert client.post("/api/read", json={"document": "nope"}).status_code == 404
