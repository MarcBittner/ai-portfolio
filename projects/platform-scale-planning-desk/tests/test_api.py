import json
import urllib.error

from scaledesk import llm


def test_health_and_index(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Platform scale planning desk" in client.get("/").text


def test_views(client):
    assert len(client.get("/api/capacity?g=14").json()["rows"]) == 6
    assert client.get("/api/capacity?g=99").status_code == 422
    assert client.get("/api/plan?g=8").json()["gap"] > 0
    assert client.get("/api/vendors?g=8").json()["vendors"][0]["name"] == "AWS"
    assert client.get("/api/uptime").json()["process"]["incidents"] == 12


def test_draft_offline_is_labelled(client):
    for body in ({"kind": "plan"}, {"kind": "vendor", "subject": "datadog"}, {"kind": "support", "subject": "INC-406"}):
        d = client.post("/api/draft", json=body).json()
        assert d["tier"] == "offline" and d["grounded"] and "[F1]" in d["text"] and d["facts"]


def test_draft_rejects_bad_input(client):
    assert client.post("/api/draft", json={"kind": "vendor", "subject": "nope"}).status_code == 404
    assert client.post("/api/draft", json={"kind": "support", "subject": "INC-999"}).status_code == 404
    assert client.post("/api/draft", json={"kind": "other"}).status_code == 422
    assert client.post("/api/draft", json={"kind": "plan", "growth": 500}).status_code == 422


def test_model_reply_is_checked(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr(llm, "_gateway", lambda *a, **k: ("Demand is 12 engineer-weeks [F3].", "fallback", "small model"))
    bad = client.post("/api/draft", json={"kind": "plan"}).json()
    assert not bad["grounded"] and bad["tier"] == "fallback" and "rejected" in bad["label"] and "[F1]" in bad["text"]
    monkeypatch.setattr(llm, "_gateway", lambda *a, **k: ("The first limit is the earliest to fix [F1].", "free", "free model"))
    good = client.post("/api/draft", json={"kind": "plan"}).json()
    assert good["grounded"] and good["text"].startswith("The first limit")


def test_gateway_failure_falls_back(client, monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")

    def boom(*a, **k):
        raise urllib.error.URLError("down")
    monkeypatch.setattr(llm, "_gateway", boom)
    d = client.post("/api/draft", json={"kind": "plan"}).json()
    assert d["tier"] == "offline" and "unreachable" in d["label"]
    assert json.dumps(d)


def test_eval_endpoint(client):
    assert client.get("/api/eval").json()["gate"] == "PASS"
