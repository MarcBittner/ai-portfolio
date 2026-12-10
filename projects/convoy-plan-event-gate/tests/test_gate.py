import os

import pytest
from fastapi.testclient import TestClient

from convoygate import planner
from convoygate.api import app
from convoygate.evaluate import load_test, run_eval
from convoygate.gate import evaluate_proposal
from convoygate.world import new_world

H = {"x-session": "testsession1"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    if not os.environ.get("TEST_WITH_NATS"):
        monkeypatch.delenv("NATS_URL", raising=False)
    with TestClient(app) as c:
        c.post("/api/reset", headers=H)
        yield c


def approved(events):
    return [e for e in events if e["subject"].endswith("plan.approved")]


def test_eval_every_case():
    report = run_eval()
    assert [r for r in report["rows"] if not r["ok"]] == []


def test_rules_plan_passes_including_after_a_closure():
    world = new_world()
    assert evaluate_proposal(planner.rules_plan(world), world)["passed"]
    world.close_route("R-RIVER")
    plan = planner.rules_plan(world)
    assert evaluate_proposal(plan, world)["passed"]
    assert plan["convoys"][0]["route"] == "R-RIDGE" and plan["convoys"][0]["escort"]


def test_flawed_sample_never_reaches_the_approved_subject(client):
    d = client.post("/api/draft", json={"planner": "sample"}, headers=H).json()
    assert not d["gate"]["passed"]
    assert {"NO_ESCORT", "BRIDGE_LIMIT", "TRUCK_UNAVAILABLE"} <= {v["code"] for v in d["gate"]["violations"]}
    r = client.post("/api/approve", json={"plan_id": d["plan_id"], "approver": "Sam"}, headers=H)
    assert r.status_code == 403
    assert approved(r.json()["events"]) == []


def test_high_risk_needs_two_different_people_and_publishes_once(client):
    d = client.post("/api/draft", json={"planner": "rules"}, headers=H).json()
    assert d["gate"]["review"]["approvers_required"] == 2
    body = {"plan_id": d["plan_id"], "approver": "Sam"}
    assert client.post("/api/approve", json=body, headers=H).json()["status"] == "waiting"
    assert client.post("/api/approve", json={**body, "approver": "sam"}, headers=H).json()["status"] == "waiting"
    first = client.post("/api/approve", json={**body, "approver": "Ada"}, headers=H).json()
    assert first["status"] == "published" and not first["duplicate"]
    again = client.post("/api/approve", json={**body, "approver": "Ada"}, headers=H).json()
    assert again["duplicate"]
    assert len(approved(again["events"])) == 1


def test_stale_plan_is_refused(client):
    d = client.post("/api/draft", json={"planner": "rules"}, headers=H).json()
    client.post("/api/close-route/R-RIVER", headers=H)
    r = client.post("/api/approve", json={"plan_id": d["plan_id"], "approver": "Sam"}, headers=H)
    assert r.status_code == 409
    assert "ROUTE_CLOSED" in {v["code"] for v in r.json()["gate"]["violations"]}
    assert approved(r.json()["events"]) == []


def test_model_output_is_gated_and_repaired(monkeypatch):
    import json

    from convoygate import llm

    world = new_world()
    replies = iter([json.dumps(planner.FLAWED_SAMPLE), "```json\n" + json.dumps(planner.rules_plan(world)) + "\n```"])
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply(next(replies), "free", "test model"))
    attempts, source = planner.model_plan(world)
    assert [a["gate"]["passed"] for a in attempts] == [False, True]
    assert source == "test model"


def test_model_silence_is_labelled(client):
    d = client.post("/api/draft", json={"planner": "model"}, headers=H).json()
    assert "no model answered" in d["source"] and d["gate"]["passed"]


def test_gate_latency_target():
    assert load_test(300)["met"]


def test_bad_session_header(client):
    assert client.get("/api/state", headers={"x-session": "a.b.>"}).status_code == 400
