"""The hard rule: what an agent can still do after its owner left, after a pause and after a
handover. Every verdict here comes from a real HTTP call to the services with a real token."""

LOCKER = "account-locker"


def view(client, key=LOCKER):
    return next(a for a in client.get("/api/state").json()["agents"] if a["key"] == key)


def post(client, action, key=LOCKER, **body):
    return client.post(f"/api/agents/{key}/{action}", json=body or None)


def verdicts(run):
    return {c["right"]: c["allowed"] for c in run["calls"]}


def test_four_agents_and_each_owner_left_yesterday(client):
    state = client.get("/api/state").json()
    assert len(state["agents"]) == 4
    assert all(a["stage"] == "found" and a["owner_left"] == state["yesterday"]
               for a in state["agents"])


def test_the_agent_still_works_although_its_owner_left(client):
    run = post(client, "calls").json()["runs"][0]
    assert len(run["calls"]) == 5
    assert verdicts(run) == {
        "alerts:read": True, "accounts:read": True, "accounts:lock": True,
        "tickets:write": True, "alerts:close": False,
    }
    refused = [c for c in run["calls"] if not c["allowed"]][0]
    assert refused["status"] == 403 and "does not carry" in refused["reason"]


def test_pause_refuses_the_token_the_agent_already_holds(client):
    post(client, "calls")
    agent = post(client, "pause").json()
    run = agent["runs"][-1]
    assert agent["stage"] == "paused"
    assert [c["status"] for c in run["calls"]] == [401] * 5
    assert run["same_token_as_before"] is True
    new_token = run["extra"][0]
    assert new_token["allowed"] is False and new_token["status"] == 400


def test_new_owner_gets_only_the_confirmed_rights(client):
    post(client, "calls")
    post(client, "pause")
    agent = post(client, "handover", rights=["alerts:read", "tickets:write"]).json()
    run = agent["runs"][-1]
    assert agent["stage"] == "handed_over" and agent["version"] == 2
    assert [r["key"] for r in agent["rights"]] == ["alerts:read", "tickets:write"]
    assert verdicts(run) == {
        "alerts:read": True, "accounts:read": False, "accounts:lock": False,
        "tickets:write": True, "alerts:close": False,
    }
    assert run["same_token_as_before"] is False


def test_reactivation_revives_neither_old_token_nor_old_password(client):
    post(client, "calls")
    post(client, "pause")
    run = post(client, "handover", rights=["alerts:read"]).json()["runs"][-1]
    old_token, old_secret = run["extra"]
    assert (old_token["allowed"], old_token["status"]) == (False, 401)
    assert (old_secret["allowed"], old_secret["status"]) == (False, 401)


def test_new_owner_cannot_widen_the_rights(client):
    post(client, "calls")
    post(client, "pause")
    assert post(client, "handover", rights=["alerts:close"]).status_code == 422
    assert post(client, "handover", rights=[]).status_code == 422
    assert view(client)["stage"] == "paused"


def test_steps_out_of_order_are_refused(client):
    assert post(client, "handover", rights=["alerts:read"]).status_code == 409
    assert post(client, "pause").status_code == 409
    post(client, "calls")
    assert post(client, "calls").status_code == 409
    assert post(client, "calls", key="nobody").status_code == 404


def test_two_visitors_do_not_see_each_other(app, client):
    from fastapi.testclient import TestClient

    other = TestClient(app)
    post(client, "calls")
    post(client, "pause")
    assert view(other)["stage"] == "found"
    assert view(other)["history"][0]["fingerprint"] != ""
    assert verdicts(post(other, "calls").json()["runs"][0])["alerts:read"] is True


def test_reset_brings_back_the_first_visit(client):
    post(client, "calls")
    post(client, "pause")
    client.post("/api/reset")
    agent = view(client)
    assert agent["stage"] == "found" and agent["runs"] == [] and len(agent["history"]) == 2


def test_sign_in_server_and_services_are_not_reachable_from_outside(client):
    for path in ("/oauth/token", "/oauth/introspect", "/oauth/revoke", "/svc/alerts/alerts"):
        assert client.post(path).status_code == 404
