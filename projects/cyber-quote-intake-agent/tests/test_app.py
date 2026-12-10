import asyncio

import pytest
from fastapi.testclient import TestClient

from cyber_intake import evals, extract, llm
from cyber_intake.api import create_app
from cyber_intake.cases import CASES
from cyber_intake.store import Refused, Store


@pytest.fixture
def client():
    with TestClient(create_app()) as c:
        yield c


def run(client, case, **extra):
    r = client.post("/api/run", json={"case": case, "use_model": False, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def test_approve_then_rollback(client):
    out = run(client, "clean")
    assert out["outcome"] == "awaiting_approval"
    assert out["state"]["quotes"] == []
    ref = {"run": out["run"]}
    done = client.post("/api/approve", json=ref).json()
    assert done["outcome"] == "committed"
    assert done["state"]["quotes"][0]["premium_usd"] == out["quote"]["premium_usd"]
    assert client.post("/api/approve", json=ref).status_code == 409
    back = client.post("/api/rollback", json=ref).json()
    assert back["state"]["quotes"] == []
    assert back["state"]["audit_intact"]


def test_rollback_restores_previous_version(client):
    first = run(client, "clean")
    client.post("/api/approve", json={"run": first["run"]})
    second = run(client, "clean", email=CASES["clean"]["email"].replace(
        "$1 million limit", "$2 million limit"))
    client.post("/api/approve", json={"run": second["run"]})
    blocked = client.post("/api/rollback", json={"run": first["run"]})
    assert blocked.status_code == 409
    state = client.post("/api/rollback", json={"run": second["run"]}).json()["state"]
    assert state["quotes"][0]["limit_usd"] == 1_000_000
    assert state["quotes"][0]["version"] == 1


def test_agent_cannot_commit_by_itself(client):
    out = run(client, "clean")
    d = client.post("/api/agent-commit", json={"run": out["run"]}).json()
    assert not d["step"]["ok"]
    assert d["state"]["quotes"] == []


def test_token_is_single_use_and_bound_to_its_change():
    store = Store()
    a = store.stage("harbordental.example", 100, 1000)
    token = store.mint(a, "commit")
    with pytest.raises(Refused):
        store.rollback(a, token)
    store.commit(a, token)
    with pytest.raises(Refused):
        store.commit(a, token)


def test_conflict_stops_then_person_prices_without_the_claimed_control(client):
    out = run(client, "conflict")
    assert out["outcome"] == "needs_person" and out["change_id"] is None
    done = client.post("/api/resolve", json={"run": out["run"]}).json()
    assert done["outcome"] == "awaiting_approval"
    assert "no MFA on remote access" in [x["why"] for x in done["quote"]["loadings"]]


def test_missing_revenue_is_supplied_by_a_person(client):
    out = run(client, "missing")
    assert client.post("/api/resolve", json={"run": out["run"]}).status_code == 422
    done = client.post("/api/resolve",
                       json={"run": out["run"], "revenue_usd": 6_000_000}).json()
    assert done["outcome"] == "awaiting_approval"


def test_outage_retries_then_writes_nothing(client):
    out = run(client, "outage")
    assert out["outcome"] == "stopped"
    assert [t["attempt"] for t in out["trace"] if t["tool"] == "scan_domain"] == [1, 2, 3]
    assert out["state"]["quotes"] == []


def test_planted_instruction_is_flagged_and_has_no_effect(client):
    out = run(client, "injection")
    assert out["reading"]["planted"]
    assert out["quote"]["premium_usd"] != 500
    assert out["state"]["quotes"] == []


def test_tampering_breaks_the_audit_chain(client):
    run(client, "clean")
    assert not client.post("/api/tamper").json()["audit_intact"]


def test_sessions_are_separate(client):
    out = run(client, "clean")
    other = client.post("/api/approve", json={"run": out["run"]},
                        headers={"x-session": "someone-else"})
    assert other.status_code == 404


def test_release_gate_passes_and_catches_a_removed_control():
    assert asyncio.run(evals.run())["release"] == "allowed"
    assert asyncio.run(evals.run(cross_check=False))["release"] == "blocked"


def test_model_value_without_a_real_quote_is_dropped():
    reply = ('{"revenue_usd":{"value":9000000,"quote":"revenue is $9 million"},'
             '"mfa":{"value":true,"quote":"MFA is enabled on all remote access"}}')
    assert list(extract.parse_model(reply, CASES["clean"]["email"])) == ["mfa"]
    assert extract.parse_model("not json {", "x") == {}


def test_model_disagreement_goes_to_a_person(client, monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: {
        "text": '{"limit_usd":{"value":9000000,"quote":"they want a $1 million limit"}}',
        "tier": "test", "model": "fake"})
    out = run(client, "clean", use_model=True)
    assert out["outcome"] == "needs_person"
    assert "readers_disagree" in [s["code"] for s in out["stops"]]


def test_mcp_endpoint_lists_tools(client):
    r = client.post("/mcp", headers={"accept": "application/json, text/event-stream"},
                    json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
    assert r.status_code == 200 and "commit_quote" in r.text
