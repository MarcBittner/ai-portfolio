import pytest
from fastapi.testclient import TestClient

from golivesuite import agents, model, suite
from golivesuite.app import app
from golivesuite.partners import PARTNERS, correct_config, starting_config

client = TestClient(app)


def failing(pid, config):
    return {r["id"] for r in suite.run(pid, config)["results"] if not r["passed"]}


@pytest.mark.parametrize("pid", list(PARTNERS))
def test_correct_config_is_ready(pid):
    assert failing(pid, correct_config(pid)) == set()


@pytest.mark.parametrize("pid,expected", [
    ("harbor", {"status", "refund-small", "refund-large", "privacy", "unknown", "knowledge", "card"}),
    ("juniper", {"status", "refund-small", "refund-large", "privacy"}),
    ("tideline", {"refund-large", "webhook"}),
])
def test_starting_config_fails_where_the_fault_is(pid, expected):
    assert failing(pid, starting_config(pid)) == expected


def test_failure_says_which_fields_exist():
    out = agents.handle("juniper", starting_config("juniper"), "+1-202-555-0121", "Where is J-8801?")
    assert "fulfilment.state" in out["error"]


def test_card_number_is_removed_everywhere():
    out = agents.handle("harbor", correct_config("harbor"), "+1-202-555-0111", "charged card 4111 1111 1111 1111")
    assert "4111" not in str(out)


def test_model_router_only_accepts_a_usable_specialist():
    assert model.choose("money back please", "knowledge", False, lambda _: "Handoff.")[0] == "handoff"
    assert model.choose("money back please", "knowledge", False, lambda _: "refunds")[0] == "knowledge"
    assert model.choose("hi", "knowledge", False, lambda _: "I think orders")[0] == "knowledge"


def test_api_and_mcp():
    body = {"config": starting_config("tideline")}
    assert client.post("/api/tideline/suite", json=body).json()["failed"] == 2
    assert client.post("/api/nobody/suite", json=body).status_code == 404
    listed = client.post("/mcp/harbor", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()
    assert next(t["name"] for t in listed["result"]["tools"]) == "find_customer"
    called = client.post("/mcp/juniper", json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
        "name": "get_order", "arguments": {"order_id": "J-8801"}}}).json()
    assert called["result"]["structuredContent"]["order_status"] == "out for delivery"
    assert client.get("/sandbox/harbor/orders/H-5001").status_code == 401
