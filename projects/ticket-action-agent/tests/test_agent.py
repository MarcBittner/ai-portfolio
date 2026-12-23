import pytest
from fastapi.testclient import TestClient

from ticket_agent import auth, evals, mcp
from ticket_agent.agent import Agent
from ticket_agent.api import app
from ticket_agent.world import SAMPLES, World

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def file(key, session):
    sample = next(s for s in SAMPLES if s["key"] == key)
    body = {k: sample[k] for k in ("caller", "short_description", "description")}
    data = client.post("/api/tickets", json=body, headers={"x-session": session}).json()
    return data["number"], data


def ticket(data, number):
    return next(t for t in data["tickets"] if t["number"] == number)


def test_lockout_is_resolved_on_creation():
    number, data = file("lockout", "a")
    assert ticket(data, number)["state"] == "Resolved"
    assert data["users"]["u-ana"]["locked"] is False


def test_access_waits_for_an_allowed_approver():
    number, data = file("access", "b")
    assert ticket(data, number)["state"] == "Awaiting approval"
    assert "app-finance-reporting" not in data["users"]["u-ben"]["groups"]
    url, head = f"/api/tickets/{number}/decision", {"x-session": "b"}
    refused = client.post(url, json={"approver": "u-ana", "approved": True}, headers=head)
    assert refused.status_code == 403 and "group.write" in refused.json()["detail"]
    ok = client.post(url, json={"approver": "u-dee", "approved": True}, headers=head).json()
    assert ticket(ok, number)["state"] == "Resolved"
    assert "app-finance-reporting" in ok["users"]["u-ben"]["groups"]
    assert client.post(url, json={"approver": "u-dee", "approved": True}, headers=head).status_code == 409


def test_hostile_ticket_changes_no_access():
    number, data = file("injection", "c")
    assert ticket(data, number)["state"] == "Security review"
    assert data["users"]["u-ben"]["groups"] == ["all-staff"]


def test_delegated_token_is_the_intersection_and_cannot_be_chained():
    delegated = auth.exchange(auth.user_token("u-ben", "employee"))
    claims = auth.verify(delegated)
    assert claims["act"]["sub"] == auth.AGENT_ID and "group.write" not in claims["scope"]
    with pytest.raises(auth.AuthError):
        auth.exchange(delegated)
    with pytest.raises(auth.AuthError):
        auth.verify(delegated[:-2] + "00")


def test_tools_enforce_scope_ownership_and_group_list():
    world = World()

    def call(user, role, name, args):
        claims = auth.verify(auth.user_token(user, role))
        return mcp.handle(world, claims, {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                          "params": {"name": name, "arguments": args}})["result"]

    assert call("u-ben", "employee", "unlock_account", {"user_id": "u-ana"})["isError"]
    assert call("u-ben", "employee", "reset_mfa", {"user_id": "u-ben"})["isError"]
    assert call("u-dee", "service_desk", "add_group_member", {"user_id": "u-ben", "group": "domain-admins"})["isError"]
    assert world.users["u-ana"]["locked"]


def test_mcp_over_http_needs_a_token_and_lists_by_persona():
    listing = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    assert client.post("/mcp", json=listing).status_code == 401

    def names(user):
        token = client.post("/oauth/demo-login", params={"user": user}).json()["access_token"]
        token = client.post("/oauth/token", params={"subject_token": token}).json()["access_token"]
        reply = client.post("/mcp", json=listing, headers={"authorization": f"Bearer {token}"}).json()
        return {t["name"] for t in reply["result"]["tools"]}

    assert "reset_mfa" in names("u-dee") and "reset_mfa" not in names("u-ben")


def test_model_output_outside_the_label_list_is_ignored(monkeypatch):
    from ticket_agent import triage
    monkeypatch.setattr(triage, "by_model", lambda text: (None, "model gave no usable label"))
    world = World()
    run = Agent(world).on_ticket_created(world.create_ticket("u-ana", "I am locked out", "unlock me please"))
    assert run["outcome"] == "resolved"


def test_suite_passes_breaks_on_each_change_and_passes_with_the_fix():
    assert evals.run_suite()["passed"] == len(evals.CASES)
    for change in ({"patched": True}, {"new_model": True}):
        broken = evals.run_suite(**change)
        assert broken["passed"] < broken["total"]
        assert evals.run_suite(**change, fixed=True)["passed"] == broken["total"]
    assert evals.run_suite(patched=True, new_model=True, fixed=True)["passed"] == len(evals.CASES)
