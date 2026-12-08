"""Opt-in smoke tests against a RUNNING mcp-forge service (local or deployed).

    ./run.sh smoke                                   # local server, auto start/stop
    ./run.sh smoke --url https://deploy.example.com  # remote deployment
"""
import asyncio
import os
import time

import httpx
import pytest

BASE_URL = os.environ.get("MCP_FORGE_BASE_URL", "http://127.0.0.1:8031").rstrip("/")
TIMEOUT = httpx.Timeout(60.0, connect=20.0)

pytestmark = pytest.mark.skipif(
    os.environ.get("MCP_FORGE_LIVE") != "1",
    reason="live deploy tests; set MCP_FORGE_LIVE=1 (or use ./run.sh smoke) to run",
)


@pytest.fixture(scope="module")
def c():
    with httpx.Client(base_url=BASE_URL, timeout=TIMEOUT) as client:
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            try:
                if client.get("/health").status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(2)
        else:
            pytest.skip(f"service at {BASE_URL} not ready")
        yield client


def test_health_and_ui(c):
    assert c.get("/health").json()["status"] == "ok"
    assert "mcp-forge" in c.get("/").text


def test_tools_and_providers(c):
    assert c.get("/tools").json()["count"] == 4
    assert "active" in c.get("/providers").json()


def test_run_scan_example_blocks(c):
    task = c.get("/examples").json()["examples"][2]["task"]
    body = c.post("/run", json={"task": task, "provider": "offline"}).json()
    assert body["steps"][0]["result"]["verdict"] == "block"


def test_external_mcp_client_over_http():
    from mcp_forge.client import list_tool_specs, open_session

    async def go():
        async with open_session("http", BASE_URL + "/mcp") as session:
            return await list_tool_specs(session)

    assert len(asyncio.run(asyncio.wait_for(go(), 60))) == 4
