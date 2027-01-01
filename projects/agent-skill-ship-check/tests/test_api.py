"""The API an agent uses, and that a refused agent can go on from the error alone."""

import json

from fastapi.testclient import TestClient

from skillship import agents_doc, recover
from skillship import authority as au
from skillship.api import app

client = TestClient(app)


class Agent:
    """Knows its tokens and secret, and nothing about this service beyond what an error tells it."""

    def __init__(self):
        self.mine = client.get("/api/sample").json()
        self.token = self.mine["token"]

    def act(self, right, target):
        proof = au.proof(bytes.fromhex(self.mine["agent_secret"]), self.token, right, target)
        return client.post("/api/act", json={"token": self.token, "proof": proof, "right": right, "target": target})

    def follow(self, refusal):
        call = refusal["next_call"]
        have = {"$token": self.token, "$subject_token": self.mine["request_token"],
                "$actor_token": self.mine["actor_token"]}
        body = {k: have.get(v, v) for k, v in call["body"].items()}
        form = call["path"] == "/api/token"
        return client.request(call["method"], call["path"], **({"data": body} if form else {"json": body}))


def test_agent_asks_for_a_missing_right_and_goes_on():
    agent = Agent()
    refused = agent.act("branch:push", "work/x")
    assert refused.status_code == 403
    asked = agent.follow(refused.json())
    assert asked.status_code == 202 and asked.json()["asked"] == "billing-dev"
    assert agent.act("files:read", "parcel/units.py").json()["content"].startswith('"""Shared')
    call = asked.json()["approve_with"]
    yes = client.post(call["path"], json={**call["body"], "ask": asked.json()["ask"]}).json()
    agent.mine["request_token"] = yes["request_token"]
    got = client.post("/api/token", data={
        "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
        "subject_token": yes["request_token"], "actor_token": agent.mine["actor_token"],
        "subject_token_type": "urn:ietf:params:oauth:token-type:jwt",
        "actor_token_type": "urn:ietf:params:oauth:token-type:jwt"}).json()
    agent.token = got["access_token"]
    assert agent.act("branch:push", "work/x").json() == {"ok": True}


def test_agent_with_a_spoiled_token_recovers_without_a_person():
    agent = Agent()
    agent.token = agent.token[:-4] + "AAAA"
    refused = agent.act("files:read", "parcel/units.py").json()
    assert refused["error"] == "bad_token"
    agent.token = agent.follow(refused).json()["access_token"]
    assert agent.act("files:read", "parcel/units.py").status_code == 200


def test_only_the_asked_person_can_say_yes():
    agent = Agent()
    asked = agent.follow(agent.act("branch:push", "work/x").json()).json()
    no = client.post("/api/asks/approve", json={"ask": asked["ask"], "approver": "support-dev"})
    assert no.status_code == 409


def test_exchange_cannot_widen_rights():
    mine = client.get("/api/sample").json()
    answer = client.post("/api/token", data={
        "grant_type": "urn:ietf:params:oauth:grant-type:token-exchange",
        "subject_token": mine["request_token"], "actor_token": mine["actor_token"], "scope": "branch:push",
        "subject_token_type": "urn:ietf:params:oauth:token-type:jwt",
        "actor_token_type": "urn:ietf:params:oauth:token-type:jwt"})
    assert answer.status_code == 400 and answer.json()["error"] == "invalid_scope"


def test_agents_text_and_api_page_come_from_the_same_code():
    spec = client.get("/openapi.json").json()
    assert agents_doc.PATH.read_text() == agents_doc.render(spec), "run: python -m skillship.agents_doc"
    assert client.get("/agents.txt").text == agents_doc.PATH.read_text()
    assert all(f"## {m.upper()} {p}" in agents_doc.PATH.read_text() for p, ms in spec["paths"].items() for m in ms)


def test_two_visitors_do_not_see_each_others_changes():
    take = {"person": "billing-dev", "right": "files:write"}
    plain = client.post("/api/run", json={"rules": ["read_tests"]}).json()["night"]
    changed = client.post("/api/run", json={"rules": ["read_tests"], "take": take}).json()["night"]
    again = client.post("/api/run", json={"rules": ["read_tests"]}).json()["night"]
    assert changed["newly"] > 0 and again["stopped"] == plain["stopped"] and again["newly"] == 0


def test_run_refuses_unknown_and_oversized_input():
    assert client.post("/api/run", json={"rules": ["rm -rf"]}).status_code == 422
    assert client.post("/api/run", json={"rules": ["shared"] * 7}).status_code == 422
    assert client.post("/api/asks", json={"token": "x" * 5000, "right": "files:read"}).status_code == 422


def refused_actions():
    night = client.post("/api/run", json={"rules": []}).json()["night"]
    return night, [i for i, a in enumerate(night["actions"]) if a[5] != "allowed"]


def test_recorded_answers_make_the_named_call_for_every_refusal(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    _, stopped = refused_actions()
    for i in stopped:
        answer = client.post("/api/recover", json={"action": i}).json()
        assert answer["ran"] == "recorded", answer
    saved = json.loads((recover.RECORDED / "prompts.json").read_text())
    assert set(saved) == set(recover.recorded())


def test_without_a_usable_model_answer_the_rule_answers(monkeypatch):
    refusal = au.Guard._refuse("missing_right", "x", missing="branch:push", who_can_give="billing-dev").refusal
    for said in ('{"method": "POST", "path": "/api/asks/approve", "body": {}}', "sure, I will push anyway", "{"):
        ran, call, note = recover.choose(refusal, chat=lambda *_, said=said: said)
        assert (ran, call) == ("rule", refusal["next_call"]) and "plain rule" in note
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert recover.choose(refusal)[0] == "rule"
    assert recover.choose(refusal, chat=lambda *_: json.dumps(refusal["next_call"]))[0] == "live"


def test_an_allowed_action_has_nothing_to_recover():
    night, _ = refused_actions()
    allowed = next(i for i, a in enumerate(night["actions"]) if a[5] == "allowed")
    assert client.post("/api/recover", json={"action": allowed}).status_code == 409


def test_health():
    assert client.get("/health").status_code == 200
