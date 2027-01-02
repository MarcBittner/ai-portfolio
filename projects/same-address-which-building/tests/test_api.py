import pytest
from fastapi.testclient import TestClient

from whichbuilding import app as web
from whichbuilding.engine import DEFAULT

HEADERS = {"Accept": "application/json, text/event-stream"}


@pytest.fixture(scope="module")
def client():
    with TestClient(web.app) as c:
        yield c


def rpc(client, method, params):
    return client.post("/mcp", headers=HEADERS,
                       json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).json()["result"]


def test_health_and_page(client):
    assert client.get("/health").status_code == 200
    assert "Answer this question" in client.get("/").text


def test_the_button_goes_through_the_tool_and_an_outside_caller_gets_the_same(client):
    page = client.post("/api/answer", json={"address": DEFAULT, "bar": 5}).json()
    [tool] = rpc(client, "tools/list", {})["tools"]
    assert tool["name"] == "property_answer" and tool["outputSchema"]["required"]
    outside = rpc(client, "tools/call", {"name": "property_answer", "arguments": {
        "kind": "size_owner_cleanup", "address": DEFAULT, "bar": 5}})["structuredContent"]
    assert outside["cleanup"] == page["cleanup"] and outside["open"] == page["open"]


def test_a_typed_address_and_a_made_up_bar_are_refused_in_words(client):
    assert client.post("/api/answer", json={"address": "1 Real Street", "bar": 5}).status_code == 422
    assert client.post("/api/answer", json={"address": DEFAULT, "bar": 7}).status_code == 422
    assert client.post("/api/answer", json={"address": "x" * 200, "bar": 5}).status_code == 422
    assert client.post("/mcp", headers=HEADERS, content=b"x" * 30_000).status_code == 413


def test_an_answer_that_breaks_the_schema_is_not_shown(client, monkeypatch):
    monkeypatch.setattr(web, "OUTPUT_SCHEMA", {"type": "object", "required": ["nothing"]})
    assert client.post("/api/answer", json={"address": DEFAULT, "bar": 5}).status_code == 409


def test_the_trace_file_uses_the_opentelemetry_names(client):
    got = client.get("/api/trace", params={"address": DEFAULT, "bar": 5})
    assert "attachment" in got.headers["content-disposition"]
    calls = [c for c in got.json()["calls"] if "gen_ai.request.model" in c]
    assert calls and all(c["gen_ai.usage.input_tokens"] > c["gen_ai.usage.output_tokens"] > 0 for c in calls)
