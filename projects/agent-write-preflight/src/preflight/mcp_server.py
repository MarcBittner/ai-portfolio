"""The MCP server (streamable HTTP). It lists the connected tools and passes every call through the gate."""
import json
from collections.abc import Callable
from contextlib import asynccontextmanager

import anyio
import mcp_types as types
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPASGIApp, StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings

Backend = tuple[Callable[[], list[dict]], Callable[[str, dict], dict]]  # tool definitions, call


def build_server(name: str, backend: Callable[[object], Backend]) -> Server:
    """`backend` picks the tools for one HTTP request."""
    async def list_tools(ctx, _params) -> types.ListToolsResult:
        tools, _ = backend(ctx.request)
        return types.ListToolsResult(tools=[types.Tool(
            name=t["name"], description=t.get("description"),
            input_schema=t.get("inputSchema") or t.get("input_schema") or {"type": "object"}) for t in tools()])

    async def call_tool(ctx, params) -> types.CallToolResult:
        _, call = backend(ctx.request)
        result = await anyio.to_thread.run_sync(call, params.name, params.arguments or {})
        return types.CallToolResult(content=[types.TextContent(type="text", text=json.dumps(result))],
                                    structured_content=result, is_error=not result.get("ok"))

    return Server(name, instructions="Writes go through a gate. A refusal names the field, the rule and what is "
                                     "allowed. Some writes wait for a person, who approves outside this connection.",
                  on_list_tools=list_tools, on_call_tool=call_tool)


class McpEndpoint:
    """One server as an ASGI app without sessions: every request stands alone, so a restart loses nothing."""

    def __init__(self, server: Server, security: TransportSecuritySettings | None = None):
        self.server, self.security = server, security
        self.manager: StreamableHTTPSessionManager | None = None

    @asynccontextmanager
    async def run(self):
        self.manager = StreamableHTTPSessionManager(self.server, json_response=True, stateless=True,
                                                    security_settings=self.security, max_request_body_size=200_000)
        async with self.manager.run():
            yield

    async def __call__(self, scope, receive, send) -> None:
        await StreamableHTTPASGIApp(self.manager)(scope, receive, send)
