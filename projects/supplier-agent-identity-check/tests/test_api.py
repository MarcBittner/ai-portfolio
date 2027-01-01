import pytest
from fastapi.testclient import TestClient

from agentcheck.app import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health(client):
    assert client.get("/health").status_code == 200


def test_check_gives_one_answer_with_evidence(client):
    body = client.post("/api/check", json={"break": "second_card"}).json()
    assert body["headline"] == "Refused at check 3. The order was not sent."
    assert body["orders_received"] == 0
    assert body["comparison"].startswith("An ordinary secure connection would have sent this order.")
    assert all(c["evidence"] for c in body["checks"][:3])


def test_only_the_suggested_fault_carries_the_comparison(client):
    assert client.post("/api/check", json={"break": "card_expired"}).json()["comparison"] is None


@pytest.mark.parametrize("body", [
    {"break": "evil.com"}, {"break": ""}, {"break": "nothing", "domain": "evil.com"}, {"break": ["nothing"]}, {},
])
def test_only_the_eight_words_are_accepted(client, body):
    assert client.post("/api/check", json=body).status_code == 422


def test_mcp_tool_gives_the_same_answer(client):
    headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}

    def call(method, params, ident):
        body = {"jsonrpc": "2.0", "id": ident, "method": method, "params": params}
        return client.post("/mcp", json=body, headers=headers).json()["result"]

    tools = call("tools/list", {}, 1)["tools"]
    assert [t["name"] for t in tools] == ["check_supplier_agent"]
    answer = call("tools/call", {"name": "check_supplier_agent", "arguments": {"broken": "second_card"}}, 2)
    assert answer["structuredContent"]["stopped_at"] == 3
    assert answer["structuredContent"]["orders_received"] == 0
