import json

from pilotdesk import llm

BODY = {"preset": "transmission-helicopter"}


def test_health(client):
    r = client.get("/health").json()
    assert r["status"] == "ok" and r["gateway"] is False


def test_scope_and_memo_without_a_model(client):
    r = client.post("/api/scope", json=BODY).json()
    assert r["sizing"]["total_days"] > 0 and r["quality"]["images"] == 240
    m = client.post("/api/scope/memo", json=BODY).json()
    assert m["source"] == "deterministic" and "[S1]" in m["text"]


def test_unknown_preset(client):
    assert client.post("/api/scope", json={"preset": "x"}).status_code == 404


def test_validate_returns_map_and_verdicts(client):
    r = client.post("/api/validate", json={**BODY, "threshold": 0.6}).json()
    assert r["pick"]["threshold"] == 0.6 and len(r["sweep"]) == 14
    assert set(r["verdicts"]) == set(r["labels"]) and r["map"]["points"]


def test_deliver_flow(client):
    prop = client.post("/api/workorders/propose", json=BODY).json()
    ids = [o["id"] for o in prop["orders"][:2]]
    r = client.post("/api/workorders/deliver", json={**BODY, "approved": ids, "repeat": True, "fail_first": True}).json()
    first, second = r["rounds"]
    assert r["created_in_target"] == 2
    assert sum(x["status"] == "not sent" for x in first) == len(prop["orders"]) - 2
    assert {x["status"] for x in second if x["order"] in ids} == {"duplicate suppressed"}
    assert any(len(x["attempts"]) == 2 for x in first)


def test_deliver_nothing_approved(client):
    r = client.post("/api/workorders/deliver", json=BODY).json()
    assert r["created_in_target"] == 0


def test_ask_abstains_without_calling_a_model(client, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("model must not be called")

    monkeypatch.setattr(llm, "chat", boom)
    r = client.post("/api/ask", json={"question": "What does the contract cost?"}).json()
    assert r["source"] == "abstained" and r["ids"] == []


def test_ask_deterministic_cites_fact(client):
    r = client.post("/api/ask", json={"question": "Does our imagery leave our network?"}).json()
    assert r["source"] == "deterministic" and "[F1]" in r["text"]


def _fake(text):
    return lambda *a, **k: {"text": text, "tier": "fallback", "model": "qwen", "label": "cpu"}


def test_ask_keeps_a_checked_model_answer(client, monkeypatch):
    monkeypatch.setattr(llm, "chat", _fake("Imagery stays in your storage, read through a read-only role [F1]."))
    r = client.post("/api/ask", json={"question": "Does our imagery leave our network?"}).json()
    assert r["source"] == "model" and "fallback" in r["label"]


def test_ask_rejects_invented_fact(client, monkeypatch):
    monkeypatch.setattr(llm, "chat", _fake("It never leaves [F9] and is deleted in 90 days [F1]."))
    r = client.post("/api/ask", json={"question": "Does our imagery leave our network?"}).json()
    assert r["source"] == "rejected" and "Showing the deterministic" in r["label"]


def test_eval_endpoint(client):
    r = client.get("/api/eval").json()
    assert r["pass"] and "Gates" in r["table"]
    json.dumps(r)


def test_index(client):
    assert "Grid inspection pilot desk" in client.get("/").text
