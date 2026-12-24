"""The real MCP client from the SDK, over HTTP, against the same app the page uses."""
import asyncio
import threading
import time

import httpx
import pytest
import uvicorn
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.shared._httpx_utils import create_mcp_http_client

from answer_replay.api import create_app


@pytest.fixture(scope="module")
def url(tmp_path_factory):
    with pytest.MonkeyPatch.context() as env:
        env.setenv("PUBLIC_HOSTS", "answers.example.org")
        app = create_app(tmp_path_factory.mktemp("mcp"))
    server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.02)
    yield f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}/mcp"
    server.should_exit = True
    thread.join(5)


def call(url, *requests, host=None):
    async def run():
        async with (create_mcp_http_client(headers={"host": host} if host else None) as http,
                    Client(streamable_http_client(url, http_client=http)) as client):
            return [(await client.call_tool("get_verified_steps", r)).structured_content for r in requests]
    return asyncio.run(run())


def test_steps_question_and_no_answer(url):
    steps, question, none = call(
        url, {"question": "how do I pay a bill now", "build": "8.4.0"},
        {"question": "I want my voicemails as text", "build": "8.4.0"},
        {"question": "someone stole my phone, block it", "build": "8.4.0"})
    assert steps["status"] == "steps" and steps["evidence"]["build"] == "8.4.0"
    assert question["question"]["fact"] == "plan"
    assert none["status"] == "no_verified_answer" and none["steps"] == []
    after = call(url, {"question": "I want my voicemails as text", "build": "8.4.0", "facts": {"plan": "monthly"},
                       "conversation_id": question["conversation_id"]})
    assert after[0]["evidence"]["answer"] == "A-03"


def test_the_public_host_is_let_in_and_another_one_is_not(url):
    ask = {"question": "how do I pay a bill now", "build": "8.4.0"}
    assert call(url, ask, host="answers.example.org")[0]["status"] == "steps"
    with pytest.raises(BaseException):  # noqa: B017  the SDK wraps the refusal in a group
        call(url, ask, host="other.example.org")
    r = httpx.post(url, json={}, headers={"host": "other.example.org"})
    assert (r.status_code, r.text) == (421, "Invalid Host header")


def test_an_assistant_cannot_approve(url):
    async def names():
        async with Client(url) as client:
            return [t.name for t in (await client.list_tools()).tools]
    assert asyncio.run(names()) == ["get_verified_steps", "list_builds"]


def test_the_page_gets_the_same_result_as_an_mcp_client(url):
    ask = {"question": "how do I pay a bill now", "build": "8.4.0"}
    with httpx.Client() as visitor:
        name = visitor.get(url.replace("/mcp", "/api/overview")).json()["library"]
        page = visitor.post(url.replace("/mcp", "/api/ask"), json=ask).json()
    assert page["reply"] == call(f"{url}?library={name}", ask)[0]
    bad = httpx.post(url.replace("/mcp", "/api/ask"), json={**ask, "facts": {"plan": "gold"}})
    assert bad.status_code == 422 and "prepaid" in bad.text
