import asyncio
import socket
import threading
import time

import pytest
from fastapi.testclient import TestClient

from signalmcp.api import app, create_app

client = TestClient(app)


def test_health_and_examples():
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/examples").json()["examples"]) == 5


def test_burst_flow_changes_the_answer():
    q = {"question": "What is happening with Lumen Bikes today?"}
    before = client.post("/ask", json=q).json()
    assert "spike days: none" in before["answer"]
    burst = client.post("/ingest/burst").json()
    assert burst["accepted"] == 24 and burst["rejected"] == 4 and burst["first_time"]
    after = client.post("/ask", json=q).json()
    assert "2026-12-07" in after["answer"] and "recall" in after["answer"]
    second = client.post("/ingest/burst").json()
    assert second["accepted"] == 0 and not second["first_time"]


def test_ingest_endpoint_validates():
    ok = client.post("/ingest", json={"platform": "video", "records": [
        {"video_id": "v1", "caption": "Fernhill Tea is great", "channel": "c",
         "ts": 1796640000}]}).json()
    assert ok["accepted"] == 1
    assert client.post("/ingest", json={"platform": "video", "records": [{}]}
                       ).json()["rejected"] == 1
    big = {"platform": "video", "records": [{}] * 501}
    assert client.post("/ingest", json=big).status_code == 422


def test_body_cap():
    r = client.post("/ask", content=b"x" * 70_000, headers={"content-type": "application/json"})
    assert r.status_code == 413


def test_eval_endpoint():
    assert client.get("/eval").json()["passed"] is True


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def http_server():
    import uvicorn
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(create_app(), host="127.0.0.1", port=port,
                                           log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=10)


def test_mcp_over_http(http_server):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    async def go():
        async with streamablehttp_client(http_server + "/mcp") as (r, w, _), \
                ClientSession(r, w) as s:
            await s.initialize()
            names = {t.name for t in (await s.list_tools()).tools}
            assert names == {"search_posts", "topic_trend", "compare_brands", "get_post",
                             "ingest_status"}
            res = await s.call_tool("topic_trend", {"brand": "Quark Sneakers", "days": 7})
            assert not res.isError
            assert res.structuredContent["spike_days"] == ["2026-12-06"]
            bad = await s.call_tool("topic_trend", {"brand": "Quark Sneakers", "days": 99})
            assert bad.isError

    asyncio.run(asyncio.wait_for(go(), 60))


def test_two_phase_ask_then_narrate():
    first = client.post("/ask", json={"question": "Compare all brands", "narrate": False}).json()
    assert first["source"] == "template" and first["ask_id"]
    again = client.post("/narrate", json={"ask_id": first["ask_id"]})
    assert again.status_code == 200 and again.json()["steps"] == first["steps"]
    assert client.post("/narrate", json={"ask_id": first["ask_id"]}).status_code == 404
