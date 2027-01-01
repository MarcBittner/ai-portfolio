import asyncio
import json

import pytest
from mcp.shared.memory import create_connected_server_and_client_session as connect
from starlette.testclient import TestClient

from nextstep.mcp_server import build_server
from nextstep.web import build_app


@pytest.fixture
def client(desk, monkeypatch):
    monkeypatch.delenv("DRAFT_MODEL_URL", raising=False)
    with TestClient(build_app(desk)) as c:
        yield c


def post(client, path, body, visitor="visitor-one"):
    return client.post(path, json=body, headers={"X-Visitor": visitor})


ASK = {"firm": "Halvern Castings", "setting": "proven"}


def test_the_agent_has_two_tools_and_neither_writes(desk):
    async def listed():
        async with connect(build_server(desk)) as c:
            return (await c.list_tools()).tools

    tools = asyncio.run(listed())
    assert sorted(t.name for t in tools) == ["get_firm_facts", "propose_next_step"]
    assert all(t.outputSchema and t.annotations.readOnlyHint for t in tools)


def test_two_presses_make_one_task(client):
    version = post(client, "/api/next", ASK).json()["proposal"]["version"]
    first = post(client, "/api/yes", {**ASK, "version": version}).json()
    second = post(client, "/api/yes", {**ASK, "version": version}).json()
    assert not first["again"] and second["again"] and second["tasks"] == 1
    assert first["task"]["Subject"] == "Call Priya Raman" and first["task"]["Status"] == "Not Started"


def test_a_stale_yes_is_refused_with_the_changed_fact_and_the_step_is_worked_out_again(client):
    version = post(client, "/api/next", ASK).json()["proposal"]["version"]
    post(client, "/api/arrive", ASK)
    refused = post(client, "/api/yes", {**ASK, "version": version})
    assert refused.status_code == 409 and "Priya Raman filled in a web form" in refused.json()["changed"]
    again = post(client, "/api/next", ASK).json()
    assert again["proposal"]["step"] == "wait" and again["proposal"]["version"] != version
    assert post(client, "/api/yes", {**ASK, "version": again["proposal"]["version"]}).status_code == 200


def test_visitors_do_not_see_each_other_and_reset_brings_back_the_first_visit(client):
    post(client, "/api/arrive", ASK)
    assert post(client, "/api/next", ASK, "visitor-two").json()["proposal"]["step"] == "call"
    assert post(client, "/api/next", ASK).json()["proposal"]["step"] == "wait"
    post(client, "/api/reset", {})
    assert post(client, "/api/next", ASK).json()["proposal"]["step"] == "call"


@pytest.mark.parametrize("body, status", [
    ({"firm": "x", "setting": "proven"}, 422), ({"firm": ["a"], "setting": "proven"}, 422),
    ({"firm": "Halvern Castings", "setting": "mine"}, 422), ({"firm": "x" * 5000}, 413)])
def test_bad_input_is_refused(client, body, status):
    assert post(client, "/api/next", body).status_code == status


def test_without_a_visitor_id_or_with_unreadable_json(client):
    assert client.post("/api/next", json=ASK).status_code == 422
    assert client.post("/api/next", content=b"[" * 1500, headers={"X-Visitor": "visitor-one"}).status_code == 422


def test_health_page_and_start(client):
    assert client.get("/health").status_code == 200
    assert "Three systems disagree" in client.get("/").text
    start = client.get("/api/start").json()
    assert len(start["firms"]) == 6 and all(len(f["lines"]) == 3 for f in start["firms"])
    assert len(start["held"]) >= 3 and "row_number()" in start["sql"]
    assert "None" not in json.dumps(start["firms"])
