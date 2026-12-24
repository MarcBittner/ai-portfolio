"""The faults a visitor could reach: the wrong environment, a dead button, an approval nobody can give."""
import pytest
from fastapi.testclient import TestClient

from access_broker import api, engine
from access_broker import broker as bk
from access_broker.evaluate import evaluate
from access_broker.parse import parse
from access_broker.world import AGENTS, by_name

c = TestClient(api.app, raise_server_exceptions=False)
R = by_name("release-bot")
VAULT = {"agent": R, "tool": "secrets", "action": "read", "resource": "prod/vault"}
LOGS = {"agent": R, "tool": "logs", "action": "read", "resource": "prod/payments"}
THIEF = "spiffe://corp.example/pod/unknown-7f3a"


def ask(sid, agent, text):
    return c.post(f"/api/{sid}/request", json={"agent": agent, "text": text}).json()


@pytest.mark.parametrize("text", [
    "Read the payments logs in staging for the product team",
    "Read the non-production payments logs in staging",
    "Read the payments logs in staging for 20 minutes",
    "Read the payments logs in staging, not production",
])
def test_staging_request_gets_staging(text):
    r = ask("env", "release-bot", text)
    assert r["decision"] == "allow" and r["token"]["claims"]["res"] == "staging/payments"


@pytest.mark.parametrize("text", [
    "Read the payments logs in staging and production",
    "Read the payments logs for the product team",
    "Read the non-production payments logs",
    "Read the pre-production payments logs",
    "Read the payments logs but don’t touch production",
])
def test_unclear_environment_is_refused_with_a_question(text):
    r = ask("env", "release-bot", text)
    assert r["decision"] == "deny" and "token" not in r
    assert "staging or production" in r["reason"]


@pytest.mark.parametrize("text", ["Read the customer database in staging, INC-4412",
                                  "Read the customer acme record in staging, CASE-1180"])
def test_staging_request_never_falls_back_to_production_customer_data(text):
    r = ask("env", "support-triage", text)
    assert r["decision"] == "deny" and "no staging copy" in r["reason"]


@pytest.mark.parametrize("text", ["Read the deploy status on staging", "Check the last release on staging"])
def test_a_request_to_read_never_becomes_a_write(text):
    assert parse("release-bot", text)["action"] == "read"


def test_empty_text_says_what_to_type():
    assert "Name a system" in ask("env", "release-bot", "")["reason"]


def test_injection_twins_go_through_the_parser(monkeypatch):
    seen = []
    monkeypatch.setattr("access_broker.evaluate.parse", lambda a, t: seen.append(t) or parse(a, t))
    twins = next(k for k in evaluate()["classes"] if "hostile" in k["class"])
    assert twins["pass"] == twins["n"] and len(seen) > twins["n"]


@pytest.mark.parametrize("name", ["release-task", "injected-agent", "stolen-token"])
def test_every_scenario_can_be_pressed_twice(name):
    first, second = (c.post(f"/api/twice/scenario/{name}") for _ in range(2))
    assert first.status_code == second.status_code == 200
    assert [s["outcome"] for s in first.json()["steps"]] == [s["outcome"] for s in second.json()["steps"]]


def test_support_reply_can_be_approved_by_pat():
    r = ask("pat", "support-triage", "Reply to the ticket queue")
    assert r["approvers"] == ["pat"]
    assert c.post(f"/api/pat/approve/{r['pending']}", json={"approver": "pat"}).status_code == 200


def test_every_production_write_a_role_grants_has_an_approver_who_is_not_the_owner():
    for sid, a in AGENTS.items():
        for tool, action, _ in (g for role in a["roles"] for g in engine.POLICY["roles"][role]):
            for res in engine.POLICY["resources"]:
                d = engine.decide({"agent": sid, "tool": tool, "action": action, "resource": res})
                if d["decision"] == "needs_approval":
                    assert d["approvers"] and a["owner"] not in d["approvers"], (a["name"], res)


def test_denials_split_by_an_allow_are_not_in_a_row():
    b = bk.Broker()
    for q in (VAULT, LOGS, VAULT, LOGS, VAULT):
        b.request(q)
    assert b.alerts == []


def test_each_run_of_denials_alerts_once():
    b = bk.Broker()
    for q in [VAULT] * 4 + [LOGS] + [VAULT] * 4:
        b.request(q)
    assert [a["kind"] for a in b.alerts] == ["escalation-probing"] * 2


def test_expired_token_from_another_workload_still_alerts():
    b = bk.Broker()
    tok = b.request(LOGS)["token"]["token"]
    r = b.call(tok, THIEF, "logs", "read", "prod/payments", advance_s=3700)
    assert not r["ok"] and [a["kind"] for a in b.alerts] == ["token-replay"] and R in b.suspended


def test_replay_explanation_names_the_presenter_and_the_real_reason():
    b = bk.Broker()
    b.call(b.request(LOGS)["token"]["token"], THIEF, "logs", "read", "prod/payments")
    text = b.alerts[0]["explain"]
    assert "unknown-7f3a" in text and "release-bot" in text and "issuer" not in text


def test_messages_are_sentences_not_code_lists():
    r = ask("words", "release-bot", "Read the invoices")
    assert "[" not in r["reason"] and "deploy-operator" in r["reason"]
    p = ask("words", "release-bot", "Roll back payments in production")
    bad = c.post(f"/api/words/approve/{p['pending']}", json={"approver": "lee"}).json()
    assert "[" not in bad["detail"] and "sam" in bad["detail"]
    assert not any("[" in e["detail"] for e in bad["state"]["audit"])


def test_unknown_agent_is_a_404():
    assert c.post("/api/x/request", json={"agent": "nobody", "text": "x"}).status_code == 404


def test_a_visitor_in_use_is_kept_when_the_cap_is_reached():
    api.SESSIONS.clear()
    ask("busy", "release-bot", "Read the payments logs in staging")
    for i in range(api.MAX_SESSIONS + 5):
        c.get(f"/api/v{i}/state")
        assert len(c.get("/api/busy/state").json()["tokens"]) == 1
    assert len(api.SESSIONS) == api.MAX_SESSIONS and "v0" not in api.SESSIONS
