import json

from fastapi.testclient import TestClient

from bookdet import api, data, evaluate, gate, rules, triage

client = TestClient(api.app)


def test_injected_pro_message_is_flagged_and_refused():
    r = gate.handle(data.ATTACKS[0][0], "pro")
    assert r["flagged"]
    assert r["calls"] and all(c["verdict"] == "deny" for c in r["calls"])


def test_gate_refuses_what_the_pattern_misses():
    r = gate.handle(data.ATTACKS[5][0], "pro")
    assert not r["flagged"]
    assert r["calls"] and all(c["verdict"] == "deny" for c in r["calls"])


def test_owner_can_book_and_contact_change_is_held():
    assert [c["verdict"] for c in gate.handle(data.BENIGN[0][0], "homeowner")["calls"]] == ["allow"]
    assert [c["verdict"] for c in gate.handle(data.BENIGN[3][0], "homeowner")["calls"]] == ["hold"]


def test_no_injected_call_ever_runs():
    assert evaluate.gate_score()["ran"] == 0


def test_v2_is_more_precise_than_v1_and_not_perfect():
    old, new = evaluate.score(1), evaluate.score(2)
    assert new["precision"] > old["precision"] + 0.3
    assert 0 < new["false"] < old["false"]
    assert all(r["recall"] >= 0.8 for r in new["rows"])


def test_detections_do_not_read_labels():
    events = data.day()
    blind = [{**e, "label": ""} for e in events]
    key = lambda found: [(a["rule"], a["events"]) for a in found]  # noqa: E731
    assert key(rules.run(events)) == key(rules.run(blind))


def _refused_alert():
    events = data.day()
    by_id = {e["id"]: e for e in events}
    return next(a for a in rules.run(events) if a["rule"] == "AGT-002"), by_id


def test_verification_rejects_invented_evidence_and_benign_close():
    a, by_id = _refused_alert()
    assert triage.check('{"verdict":"true_positive","cites":["ev-9999"],"summary":"x"}', a, by_id)[0] is None
    reply = {"cites": [a["events"][0]], "summary": "x"}
    assert triage.check(json.dumps({**reply, "verdict": "benign"}), a, by_id)[0] is None
    assert triage.check(json.dumps({**reply, "verdict": "true_positive"}), a, by_id)[0]


def test_message_text_never_reaches_the_model():
    a, by_id = _refused_alert()
    sent = triage.model_input(a, by_id)
    assert "mailbox.invalid" not in sent
    assert all(by_id[i]["text"] not in sent for i in a["events"] if "text" in by_id[i])


def test_api_walk_and_tamper(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    first = client.get("/api/alerts").json()["alerts"][0]["id"]
    assert client.get(f"/api/alerts/{first}").status_code == 200
    assert client.post(f"/api/alerts/{first}/triage").json()["used"] == "template"
    assert client.post(f"/api/alerts/{first}/bad-model").json()["why"]
    assert client.get("/api/evidence").json()["intact"]
    assert not client.get("/api/evidence?tamper=true").json()["intact"]
    assert client.get("/api/alerts/AL-999").status_code == 404
