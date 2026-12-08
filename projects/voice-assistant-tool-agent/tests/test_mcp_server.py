import asyncio

from mcp.shared.memory import create_connected_server_and_client_session

from tool_agent import session
from tool_agent.mcp_server import build_server, effect_key
from tool_agent.store import Store
from tool_agent.tools import TOOLS, Ctx


async def _with_session(scopes, fn, store=None):
    store = store or Store()
    store.ensure_workspace("mcpws00001")
    server = build_server(Ctx(store, "mcpws00001", "alice"), scopes, "run1")
    async with create_connected_server_and_client_session(server) as s:
        return await fn(s)


def test_lists_only_scoped_tools():
    async def go(s):
        return {t.name for t in (await s.list_tools()).tools}

    assert asyncio.run(_with_session(session.TEMPLATES["readonly"], go)) == {
        "calendar_list", "flight_search", "memory_get", "doc_read"}


def test_every_schema_is_closed():
    assert all(t.schema["additionalProperties"] is False for t in TOOLS.values())


def test_unlisted_tool_is_refused_server_side():
    async def go(s):
        return await s.call_tool("email_send", {"to": "a@b.example", "subject": "s", "body": "b"})

    res = asyncio.run(_with_session(session.TEMPLATES["readonly"], go))
    assert res.isError and "not granted" in res.content[0].text


def test_server_validates_arguments_too():
    async def go(s):
        return await s.call_tool("calendar_add", {"title": "x", "date": "tomorrow"})

    assert asyncio.run(_with_session(session.TEMPLATES["assistant"], go)).isError


def test_same_write_twice_is_applied_once():
    store = Store()

    async def go(s):
        for _ in range(2):
            await s.call_tool("calendar_add", {"title": "Trip", "date": "2026-12-20"})

    asyncio.run(_with_session(session.TEMPLATES["assistant"], go, store))
    assert [e["title"] for e in store.snapshot("mcpws00001", "alice")["calendar"]].count("Trip") == 1


def test_effect_key_is_stable_and_argument_sensitive():
    a = effect_key("r", "calendar_add", {"title": "x", "date": "2026-12-20"})
    assert a == effect_key("r", "calendar_add", {"date": "2026-12-20", "title": "x"})
    assert a != effect_key("r", "calendar_add", {"title": "y", "date": "2026-12-20"})
