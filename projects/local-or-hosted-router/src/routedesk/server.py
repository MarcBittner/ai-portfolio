"""MCP surface over streamable HTTP (mounted at /mcp) and stdio: python -m routedesk.server"""
import asyncio
import json
import os

import jsonschema
from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.stdio import stdio_server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager

from .teams import TOKENS
from .tools import TOOLS, Calls, call


def build(calls: Calls) -> Server:
    server: Server = Server("local-or-hosted-router")

    def caller() -> tuple[str | None, str]:
        request = server.request_context.request
        if request is None:  # stdio: the token is in the environment of the process the engineer started
            return TOKENS.get(os.environ.get("ROUTER_TOKEN", "")), "stdio"
        token = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
        return TOKENS.get(token), request.headers.get("x-visitor-id") or "mcp"

    @server.list_tools()
    async def list_tools() -> list[types.Tool]:
        if caller()[0] is None:
            return []
        return [types.Tool(name=n, description=t["description"], inputSchema=t["schema"]) for n, t in TOOLS.items()]

    @server.call_tool(validate_input=False)
    async def call_tool(name: str, arguments: dict) -> types.CallToolResult:
        team, visitor = caller()
        try:
            if name in TOOLS:
                jsonschema.validate(arguments, TOOLS[name]["schema"])
            ok, answer = call(calls, team, visitor, name, arguments)
        except jsonschema.ValidationError as e:
            ok, answer = False, {"error": e.message[:200]}
        return types.CallToolResult(content=[types.TextContent(type="text", text=json.dumps(answer))], structuredContent=answer, isError=not ok)

    return server


def http_manager(calls: Calls) -> StreamableHTTPSessionManager:
    return StreamableHTTPSessionManager(app=build(calls), stateless=True, json_response=True)


async def main() -> None:
    server = build(Calls())
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
