import asyncio

import pytest

from mcp_forge.client import list_tool_specs, open_session

NAMES = {"redact_pii", "scan_prompt", "extract_fields", "score_answer"}


async def _exercise(transport: str, url: str | None = None):
    async with open_session(transport, url) as session:
        specs = await list_tool_specs(session)
        assert {s["name"] for s in specs} == NAMES
        for s in specs:
            assert s["input_schema"]["type"] == "object" and s["output_schema"]
        redact = await session.call_tool("redact_pii", {"text": "mail a@b.example"})
        assert not redact.isError
        assert redact.structuredContent["counts"] == {"EMAIL": 1}
        score = await session.call_tool(
            "score_answer", {"prediction": "x y", "reference": "x y"})
        assert score.structuredContent["verdict"] == "match"
        bad = await session.call_tool("score_answer", {"prediction": "x"})
        assert bad.isError
        bad_enum = await session.call_tool(
            "scan_prompt", {"text": "hi", "direction": "sideways"})
        assert bad_enum.isError
        too_big = await session.call_tool("redact_pii", {"text": "a" * 20_001})
        assert too_big.isError


def test_roundtrip_stdio():
    asyncio.run(asyncio.wait_for(_exercise("stdio"), 60))


def test_roundtrip_memory():
    asyncio.run(asyncio.wait_for(_exercise("memory"), 30))


def test_roundtrip_http(http_server):
    asyncio.run(asyncio.wait_for(_exercise("http", http_server + "/mcp"), 60))


def test_unknown_transport():
    async def go():
        async with open_session("carrier-pigeon"):
            pass

    with pytest.raises(ValueError):
        asyncio.run(go())
