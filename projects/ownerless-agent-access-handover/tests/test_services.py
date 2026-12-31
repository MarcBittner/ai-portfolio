"""The services trust nothing but a token the sign-in server signed and still calls good."""

from concurrent.futures import ThreadPoolExecutor

import httpx
from fastapi.testclient import TestClient
from joserfc import jwt
from joserfc.jwk import ECKey


def held_token(app, client):
    client.post("/api/agents/account-locker/calls")
    world = app.state.worlds.get(client.cookies["visitor"])
    return world.agents["account-locker"].held_token


def read_alerts(app, token):
    return httpx.get(f"{app.state.loopback.url}/svc/alerts/alerts",
                     headers={"Authorization": f"Bearer {token}"}, trust_env=False).status_code


def test_the_genuine_token_passes(app, client):
    assert read_alerts(app, held_token(app, client)) == 200


def test_the_same_claims_signed_with_another_key_are_refused(app, client):
    token = held_token(app, client)
    real = jwt.decode(token, app.state.public_keys)
    forged = jwt.encode(real.header, real.claims, ECKey.generate_key("P-256"),
                        algorithms=["ES256"])
    assert read_alerts(app, forged) == 401


def test_no_token_and_rubbish_are_refused(app, client):
    assert httpx.get(f"{app.state.loopback.url}/svc/alerts/alerts",
                     trust_env=False).status_code == 401
    assert read_alerts(app, "not-a-token") == 401


def test_many_visitors_at_once(app):
    def journey(_):
        visitor = TestClient(app)
        base = "/api/agents/account-locker"
        visitor.post(f"{base}/calls")
        visitor.post(f"{base}/pause")
        done = visitor.post(f"{base}/handover", json={"rights": ["alerts:read"]})
        return sum(call["allowed"] for call in done.json()["runs"][-1]["calls"])

    with ThreadPoolExecutor(max_workers=12) as pool:
        assert list(pool.map(journey, range(48))) == [1] * 48


def test_a_silent_service_answers_424_and_reset_recovers(client, monkeypatch):
    from agenthandover.agent_runs import AgentClient

    def silent(*_args, **_kwargs):
        raise httpx.ReadTimeout("no answer")

    with monkeypatch.context() as patch:
        patch.setattr(AgentClient, "call", silent)
        assert client.post("/api/agents/alert-reader/calls").status_code == 424
    client.post("/api/reset")
    assert client.post("/api/agents/alert-reader/calls").status_code == 200
