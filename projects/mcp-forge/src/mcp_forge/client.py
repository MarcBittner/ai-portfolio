"""MCP client sessions over stdio, in-memory, or streamable HTTP."""

import os
import sys
from contextlib import asynccontextmanager

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import get_default_environment, stdio_client
from mcp.shared.memory import create_connected_server_and_client_session

from mcp_forge.server import build_server

try:
    from mcp.client.streamable_http import streamable_http_client as _http_client
except ImportError:
    from mcp.client.streamable_http import streamablehttp_client as _http_client

TRANSPORTS = ("stdio", "memory", "http")


def default_transport() -> str:
    return os.environ.get("MCP_FORGE_TRANSPORT", "stdio")


def _stdio_params() -> StdioServerParameters:
    env = get_default_environment()
    for key in ("PYTHONPATH", "VIRTUAL_ENV"):
        if key in os.environ:
            env[key] = os.environ[key]
    return StdioServerParameters(
        command=sys.executable, args=["-m", "mcp_forge.server"], env=env)


@asynccontextmanager
async def open_session(transport: str | None = None, url: str | None = None):
    transport = transport or default_transport()
    if transport == "stdio":
        async with (
            stdio_client(_stdio_params()) as (read, write),
            ClientSession(read, write) as session,
        ):
            await session.initialize()
            yield session
    elif transport == "http":
        target = url or os.environ.get("MCP_FORGE_URL", "http://127.0.0.1:8000/mcp")
        async with (
            _http_client(target) as (read, write, _),
            ClientSession(read, write) as session,
        ):
            await session.initialize()
            yield session
    elif transport == "memory":
        async with create_connected_server_and_client_session(
            build_server()._mcp_server
        ) as session:
            yield session
    else:
        raise ValueError(f"unknown transport {transport!r}; valid: {TRANSPORTS}")


async def list_tool_specs(session: ClientSession) -> list[dict]:
    listed = await session.list_tools()
    return [
        {"name": t.name, "description": t.description or "",
         "input_schema": t.inputSchema, "output_schema": t.outputSchema}
        for t in listed.tools
    ]
