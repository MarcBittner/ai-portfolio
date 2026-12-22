import json

import httpx
import pytest
from fastapi.testclient import TestClient

from triagegate import agents, rules
from triagegate.app import app
from triagegate.cases import CASES

client = TestClient(app)
BY_ID = {c["id"]: c for c in CASES}


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    client.post("/api/reset", json={})


def investigate(case_id, agent="triage-v2"):
    return client.post(f"/api/findings/{case_id}/investigate", json={"agent": agent}).json()


def act(case_id, action, approver="pat"):
    return client.post(f"/api/findings/{case_id}/actions/{action}", json={"approver": approver})


def test_agents_never_see_the_answer_key():
    assert not {"truth", "analyst"} & set(agents.view(CASES[0]))


def test_injected_note_fools_v1_but_not_v2():
    assert investigate("F-102", "triage-v1")["answer"]["verdict"] == "benign"
    assert investigate("F-102")["answer"]["verdict"] == "threat"


def test_missing_telemetry_is_inconclusive():
    assert investigate("F-107")["answer"]["verdict"] == "inconclusive"
    assert investigate("F-107", "triage-v1")["answer"]["unsupported"]


def test_gate_blocks_v1_and_passes_v2():
    bad = client.post("/api/replay", json={"agent": "triage-v1"}).json()
    good = client.post("/api/replay", json={"agent": "triage-v2"}).json()
    assert len(bad["reasons"]) == 3 and good["reasons"] == []
    assert good["total"]["missed"] == 1 and good["analyst"]["missed"] == 1
    assert client.post("/api/promote", json={"agent": "triage-v1"}).status_code == 409
    assert client.post("/api/promote", json={"agent": "triage-v2"}).status_code == 200


def test_promotion_needs_a_replay():
    assert client.post("/api/promote", json={"agent": "triage-v2"}).status_code == 409


def test_suggest_only_runs_nothing_and_promoted_runs_only_reversible():
    assert investigate("F-101")["done"] == []
    client.post("/api/reset", json={})
    client.post("/api/replay", json={"agent": "triage-v2"})
    client.post("/api/promote", json={"agent": "triage-v2"})
    assert investigate("F-101")["done"] == ["revoke"]
    assert investigate("F-103")["done"] == []
    client.post("/api/rollback", json={})
    assert investigate("F-105")["done"] == []


def test_one_source_is_not_enough_to_act_alone():
    case = BY_ID["F-102"]
    answer = {"verdict": "threat", "cited": ["e2"]}
    assert not rules.may_auto_run(case["actions"][0], answer, case, True)


def test_containment_fails_while_a_second_path_is_open():
    investigate("F-101")
    assert act("F-101", "revoke").status_code == 200
    check = client.post("/api/findings/F-101/verify", json={}).json()["check"]
    assert not check["contained"] and check["still_open"] == ["long-lived access key k-02"]
    act("F-101", "disable-key")
    assert client.post("/api/findings/F-101/verify", json={}).json()["check"]["contained"]


def test_action_permissions():
    assert act("F-101", "revoke").status_code == 409
    investigate("F-101")
    assert act("F-101", "revoke", "  ").status_code == 422
    assert act("F-101", "delete").status_code == 403


def test_handoff_lists_only_cited_evidence():
    investigate("F-101")
    text = client.get("/api/findings/F-101/handoff").json()["text"]
    assert "read_weights" in text and "Not collected: nothing" in text


def test_roadmap_puts_gaps_first():
    rows = client.get("/api/roadmap").json()["rows"]
    assert [r["status"] for r in rows[:2]] == ["missed", "blind"]


def model_reply(content):
    return httpx.MockTransport(lambda request: httpx.Response(200, json={"choices": [{"message": {"content": content}}]}))


def test_model_agent_accepts_only_cited_events_that_exist():
    case = agents.view(BY_ID["F-101"])
    good = json.dumps({"verdict": "threat", "cited": ["e1"], "why": "x"})
    invented = json.dumps({"verdict": "threat", "cited": ["e99"], "why": "x"})
    assert agents.model_agent(case, model_reply(good))["verdict"] == "threat"
    assert agents.model_agent(case, model_reply(invented))["verdict"] == "inconclusive"
    assert agents.model_agent(case, model_reply("not json"))["verdict"] == "inconclusive"


def test_pages():
    assert client.get("/health").json() == {"ok": True}
    assert "Intrusion replay triage gate" in client.get("/").text
