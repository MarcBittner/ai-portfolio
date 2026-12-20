import pytest
from fastapi.testclient import TestClient

from rolloutconsole import api, flags, guard

c = TestClient(api.app)
ALL = 'mutation{setRollout(percent:100,actor:"t"){percent}}'
ASK = "mutation($u:String!,$q:String!){ask(userId:$u,question:$q){text source redactions sent}}"


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    flags.store.reset()
    guard.limiter.hits.clear()


def q(query, **v):
    return c.post("/graphql", json={"query": query, "variables": v}).json()


def test_health_headers_and_page():
    r = c.get("/health")
    assert r.json()["status"] == "ok"
    assert r.headers["x-content-type-options"] == "nosniff" and "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert "Assistant rollout console" in c.get("/").text


def test_user_outside_rollout_cannot_ask_then_can_after_rollout():
    out = next(u for u in (f"user-{i}" for i in range(50)) if flags.bucket(u) >= 10)
    assert "off for this user" in q(ASK, u=out, q="hi")["errors"][0]["message"]
    q(ALL)
    assert q(ASK, u=out, q="what if it rains?")["data"]["ask"]["source"] == "offline"


def test_ask_redacts_before_answering():
    q(ALL)
    r = q(ASK, u="u1", q="mail jo@x.com about a cheap trip")["data"]["ask"]
    assert r["redactions"] == ["email"] and "jo@x.com" not in r["sent"]


def test_slow_model_halts_the_feature_through_the_api():
    q(ALL)
    q('mutation{injectDelay(ms:2000,actor:"t"){injectMs}}')
    for _ in range(5):
        q(ASK, u="u1", q="plan a weekend")
    assert q("{flag{halted haltReason}}")["data"]["flag"]["halted"]
    assert "halted by guardrail" in q(ASK, u="u1", q="x")["errors"][0]["message"]
    assert q("{audit(limit:1){actor action}}")["data"]["audit"][0] == {"actor": "guardrail", "action": "auto-halt"}


def test_rate_limit_and_bad_rollout():
    q(ALL)
    for _ in range(20):
        q(ASK, u="u1", q="hi")
    assert "rate limited" in q(ASK, u="u1", q="hi")["errors"][0]["message"]
    assert "0-100" in q('mutation{setRollout(percent:101,actor:"t"){percent}}')["errors"][0]["message"]


def test_contract_endpoint():
    sdl = c.get("/api/schema").json()["sdl"]
    r = c.post("/api/contract", json={"old": sdl, "new": sdl.replace("bucket: Int!  ", "")}).json()
    assert not r["ok"] and "Viewer.bucket was removed" in r["breaking"]
    assert c.post("/api/contract", json={"old": sdl, "new": "type {"}).status_code == 422
