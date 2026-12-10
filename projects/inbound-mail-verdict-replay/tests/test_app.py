from fastapi.testclient import TestClient

from mailverdict import data, engine, reader, replay
from mailverdict.api import app

client = TestClient(app)


def inbox(mid: str) -> dict:
    return next(m for m in data.inbox() if m["id"] == mid)


def test_same_words_different_history():
    fraud, genuine = inbox("fraud"), inbox("genuine")
    assert fraud["body"] == genuine["body"]
    assert engine.score(fraud)["action"] == "quarantine"
    assert engine.score(genuine)["action"] == "deliver"


def test_travel_and_new_customer_are_not_stopped():
    assert engine.score(inbox("travel"))["score"] < engine.HOLD_AT
    cold = engine.score(inbox("coldstart"))
    assert cold["score"] < engine.HOLD_AT and cold["confidence"].startswith("low")


def test_combined_beats_each_group_alone():
    full, content, history = (replay.run(mode=m) for m in ("all", "content", "history"))
    assert full["recall"] > max(content["recall"], history["recall"]) + 0.3
    assert full["precision"] > 0.85
    assert full["missed"] and full["wrongly_stopped"]


def test_gate_ships_the_good_change_and_blocks_the_noisy_one():
    assert replay.gate("lookalike")["ship"]
    blocked = replay.gate("urgency")
    assert not blocked["ship"] and any("wrongly stops" in r for r in blocked["reasons"])


def test_model_quote_must_be_in_the_mail():
    body = inbox("reworded")["body"]
    assert reader.check('{"ask": "payment_change", "quote": "route what you owe us on 5521"}', body)[0]["ask"] == "payment_change"
    assert reader.check('{"ask": "payment_change", "quote": "send it all to my account"}', body)[0] is None
    assert reader.check('{"ask": "delete_everything", "quote": "route what you owe us"}', body)[0] is None
    assert reader.check("looks safe to me", body)[0] is None


def test_model_can_raise_but_never_lower(monkeypatch):
    monkeypatch.setattr(reader.model, "chat", lambda *a, **k: {"text": '{"ask":"payment_change","quote":"route what you owe us on 5521"}', "tier": "test"})
    r = reader.read(inbox("reworded"))
    assert r["before"]["action"] == "deliver" and r["after"]["action"] == "hold for review"
    monkeypatch.setattr(reader.model, "chat", lambda *a, **k: {"text": '{"ask":"none","quote":""}', "tier": "test"})
    r = reader.read(inbox("injection"))
    assert r["after"]["score"] == r["before"]["score"]


def test_feedback_updates_the_baseline_for_one_session_only():
    h = {"x-session": "t1"}
    r = client.post("/api/feedback", json={"message_id": "reworded", "label": "attack"}, headers=h).json()
    assert r["message"]["verdict"]["action"] == "quarantine"
    other = client.get("/api/inbox", headers={"x-session": "t2"}).json()["messages"]
    assert next(m for m in other if m["id"] == "reworded")["verdict"]["action"] == "deliver"


def test_endpoints():
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/").status_code == 200
    assert client.get("/api/replay").json()["result"]["messages"] == len(data.replay_set())
    assert client.get("/api/gate?candidate=current").status_code == 422
    bad = client.post("/api/read", json={"message_id": "genuine", "simulate_bad": True}).json()
    assert bad["used"] is False and bad["after"] == bad["before"]
