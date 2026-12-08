import json

from ipd import llm
from ipd.samples import APPLICATIONS, HOSTS


def fake(monkeypatch, reply, tier="fallback"):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm, "_gateway", lambda s, p, v, n: (reply, tier, "small model"))


def test_health_and_samples(client):
    assert client.get("/health").json()["status"] == "ok"
    s = client.get("/api/samples").json()
    assert len(s["applications"]) == len(APPLICATIONS) and len(s["hosts"]) == len(HOSTS)
    assert client.get("/").status_code == 200


def test_review_without_model_is_labelled(client):
    r = client.post("/api/review", json={"application": APPLICATIONS[3]["app"], "use_model": True}).json()
    assert r["decision"] == "reject" and r["model"]["ran"] is False and "rule-based" in r["model"]["label"]
    assert r["manifest"] == ""


def test_model_paraphrase_changes_decision_and_is_labelled(client, monkeypatch):
    fake(monkeypatch, json.dumps({"category": "crypto_mining", "quote": "proof-of-work hashing"}))
    r = client.post("/api/review", json={"application": APPLICATIONS[2]["app"]}).json()
    assert r["decision"] == "hold" and r["model"]["tier"] == "fallback" and r["model"]["ran"]
    assert any(s["source"] == "model" for s in r["signals"]) and r["quota"]["tier"] == "trial"


def test_model_with_invented_quote_changes_nothing(client, monkeypatch):
    fake(monkeypatch, json.dumps({"category": "crypto_mining", "quote": "mining ethereum all day"}))
    r = client.post("/api/review", json={"application": APPLICATIONS[2]["app"]}).json()
    assert r["decision"] == "approve" and "adds nothing" in r["model"]["label"]


def test_invalid_json_and_offline_tier_fall_back(client, monkeypatch):
    fake(monkeypatch, "sure, it is mining")
    assert not client.post("/api/review", json={"application": APPLICATIONS[0]["app"]}).json()["model"]["ran"]
    fake(monkeypatch, "{}", tier="offline")
    assert not client.post("/api/review", json={"application": APPLICATIONS[0]["app"]}).json()["model"]["ran"]


def test_summary_rejects_invented_number(client, monkeypatch):
    res = client.post("/api/review", json={"application": APPLICATIONS[3]["app"], "use_model": False}).json()
    fake(monkeypatch, "Reject: 777 accounts share this card.")
    s = client.post("/api/summary", json={"kind": "review", "result": res}).json()
    assert not s["grounded"] and s["text"].startswith("Reject: score 120") and "rejected" in s["label"]
    fake(monkeypatch, "Reject: score 120 and no compute is granted.")
    assert client.post("/api/summary", json={"kind": "review", "result": res}).json()["grounded"] is True


def test_node_summary_and_bad_input(client):
    n = client.post("/api/node", json={"text": HOSTS[1]["text"]}).json()
    s = client.post("/api/summary", json={"kind": "node", "result": n}).json()
    assert "driver_version" in s["text"] and s["tier"] == "offline"
    assert client.post("/api/summary", json={"kind": "x", "result": {}}).status_code == 422
    assert client.post("/api/summary", json={"kind": "node", "result": {}}).status_code == 422
    assert client.post("/api/review", json={"application": {"email": "a"}}).status_code == 422
