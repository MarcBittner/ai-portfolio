from fastapi.testclient import TestClient

from timeentry.api import app

c = TestClient(app)


def test_health_and_page():
    assert c.get("/health").json()["ok"] is True
    assert "Run pipeline" in c.get("/").text


def test_events_hide_answer_key():
    e = c.post("/api/events", json={"seed": 7}).json()["events"]
    assert e and "gold" not in e[0] and "ambiguous" not in e[0]


def test_run_describe_propose_offline(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    r = c.post("/api/run", json={"seed": 7}).json()
    assert r["entries"] and r["billed_hours"] > 0
    d = c.post("/api/describe", json={"seed": 7, "entry_id": r["entries"][0]["id"]}).json()
    assert d["source"] == "template" and d["tier"] == "offline"
    if r["review"]:
        p = c.post("/api/propose", json={"seed": 7, "event_id": r["review"][0]["event_id"]}).json()
        assert p["matter"] is None and p["tier"] == "offline"


def test_unknown_ids_404():
    assert c.post("/api/describe", json={"seed": 7, "entry_id": "zz"}).status_code == 404
    assert c.post("/api/propose", json={"seed": 7, "event_id": "zz"}).status_code == 404


def test_eval_endpoint():
    d = c.get("/api/eval").json()
    assert d["failed"] == [] and d["result"]["events"] > 1000
