import pytest
from fastapi.testclient import TestClient

from trace_eval.api import create_app


@pytest.fixture()
def client():
    return TestClient(create_app(":memory:"))


def test_health_and_page(client):
    assert client.get("/health").json()["status"] == "ok"
    assert "Agent trace" in client.get("/").text


def test_preloaded(client):
    assert client.get("/api/dataset").json()["n"] == 32
    runs = client.get("/api/runs").json()["runs"]
    assert len(runs) == 1 and runs[0]["candidate"] == "v1-prod"
    t = client.get("/api/traces", params={"failed": True}).json()
    assert t["total"] == 72 and len(t["traces"]) == 19


def test_pattern_to_eval_persists_and_moves_the_score(client):
    before = client.post("/api/run", json={"candidate": "v1-prod"}).json()["pass_rate"]
    pats = {p["mode"]: p for p in client.get("/api/patterns").json()["patterns"]}
    r = client.post("/api/patterns/missed-escalation/to-eval").json()
    assert len(r["added"]) == 6 and r["eval_cases"] == 38
    assert client.post("/api/patterns/missed-escalation/to-eval").json()["added"] == []
    assert client.get("/api/patterns").json()["patterns"][0]["in_eval"] >= 0
    after = client.post("/api/run", json={"candidate": "v1-prod"}).json()["pass_rate"]
    assert after < before and pats["missed-escalation"]["count"] == 6
    fixed = client.post("/api/run", json={"candidate": "v2-fixed"}).json()
    assert fixed["pass_rate"] == 1.0 and fixed["gate"]["passed"]


def test_regressed_candidate_blocked_with_slice(client):
    body = client.post("/api/run", json={"candidate": "v3-lite"}).json()
    assert body["gate"]["passed"] is False and body["gate"]["failing_slices"] == ["account_change"]
    case = client.get(f"/api/runs/{body['run_id']}/cases/acc-00").json()
    assert case["score"]["failed"] == ["policy"] and "verify_identity" in case["score"]["reasons"]["policy"]


def test_run_reproduces(client):
    rid = client.post("/api/run", json={"candidate": "v3-lite"}).json()["run_id"]
    v = client.get(f"/api/runs/{rid}/verify").json()
    assert v["reproduced"] and v["pass_rate"] == v["stored_pass_rate"]


def test_uncalibrated_judge_refused(client):
    r = client.post("/api/run", json={"judge": "length-judge"})
    assert r.status_code == 409 and r.json()["detail"]["error"] == "judge_not_calibrated"
    assert len(client.get("/api/runs").json()["runs"]) == 1


def test_bad_input(client):
    assert client.post("/api/run", json={"candidate": "nope"}).status_code == 400
    assert client.get("/api/runs/99").status_code == 404
    assert client.get("/api/traces/zzz").status_code == 404
    assert client.post("/api/patterns/zzz/to-eval").status_code == 404


def test_explain_without_gateway_is_labelled_offline(client, monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    m = client.post("/api/patterns/id-mangled/explain").json()["model"]
    assert m["tier"] == "offline" and m["text"] == ""


def test_off_topic_model_answer_is_withheld(client, monkeypatch):
    from trace_eval import llm

    off = {"tier": "fallback", "label": "m", "text": "Contact support again."}
    monkeypatch.setattr(llm, "explain", lambda s, v="": off)
    m = client.post("/api/patterns/id-mangled/explain").json()["model"]
    assert m["text"] == "" and "off topic" in m["label"]
    ok = "The order id lost its leading zeros before lookup; keep the id as text."
    monkeypatch.setattr(llm, "explain", lambda s, v="": {"tier": "fallback", "label": "m", "text": ok})
    assert client.post("/api/patterns/id-mangled/explain").json()["model"]["text"] == ok
