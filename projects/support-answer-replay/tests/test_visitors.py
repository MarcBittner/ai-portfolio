"""Every visitor works on an own copy of the sample library, and an MCP address reads one copy but cannot change it."""
import asyncio
import threading
import time

import pytest
import uvicorn
from fastapi.testclient import TestClient
from mcp import Client

from answer_replay import llm
from answer_replay.api import create_app
from answer_replay.libraries import Libraries

STOLEN = {"question": "someone stole my phone, block it", "build": "8.4.1"}


def approve_on_the_next_build(visitor) -> dict:
    visitor.post("/api/builds/8.4.1/publish")
    rid = visitor.post("/api/answers/A-15/repair").json()["id"]
    assert visitor.post(f"/api/repairs/{rid}/approve").json()["version"] == 2
    return visitor.get("/api/overview").json()


def test_one_visitor_never_sees_what_another_one_did(tmp_path):
    app = create_app(tmp_path)
    first, second = TestClient(app), TestClient(app)
    untouched = second.get("/api/overview").json()
    changed = approve_on_the_next_build(first)
    first.post("/api/answers/A-07/repair")
    assert (changed["current"], changed["approved_repairs"]) == ("8.4.1", 1)
    assert second.get("/api/overview").json() == untouched
    assert (untouched["current"], untouched["waiting"], untouched["approved_repairs"]) == ("8.4.0", [], 0)
    second.post("/api/reset")
    assert first.get("/api/overview").json()["current"] == "8.4.1"


def test_a_reload_keeps_the_copy_and_the_oldest_copy_goes_first(tmp_path):
    libraries = Libraries(tmp_path, keep=2)
    keys = [libraries.new()[0] for _ in range(2)]
    assert libraries.of_visitor(keys[0]) is libraries.of_visitor(keys[0])
    keys.append(libraries.new()[0])
    assert [libraries.of_visitor(k) is None for k in keys] == [False, True, False]
    assert len(list(tmp_path.iterdir())) == 3
    assert libraries.of_visitor(None) is None and libraries.of_visitor("sample") is None


@pytest.fixture
def address(tmp_path):
    app = create_app(tmp_path)
    server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.02)
    yield app, f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}/mcp"
    server.should_exit = True
    thread.join(5)


def ask(url: str, arguments: dict):
    async def run():
        async with Client(url) as client:
            return await client.call_tool("get_verified_steps", arguments)
    return asyncio.run(run())


def test_an_outside_client_reads_what_this_visitor_approved(address):
    app, url = address
    name = approve_on_the_next_build(TestClient(app))["library"]
    assert ask(f"{url}?library={name}", STOLEN).structured_content["evidence"]["version"] == 2
    assert "not in the library" in ask(url, STOLEN).structured_content["message"]
    gone = ask(f"{url}?library=gone", STOLEN)
    assert gone.is_error and "Open the page" in gone.content[0].text
    # The address may be given to an assistant, so it must not work as the visitor's cookie.
    stranger = TestClient(app, cookies={"library": name})
    assert stranger.get("/api/overview").json()["current"] == "8.4.0"


def test_a_model_is_used_only_when_this_app_is_given_one(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "https://gateway.example.org")
    assert llm.configured() is None
    monkeypatch.setenv("MODEL_GATEWAY_URL", "https://gateway.example.org")
    assert llm.configured() is llm.gateway
