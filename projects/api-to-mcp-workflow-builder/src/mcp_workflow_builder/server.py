"""MCP server generated from the customer's OpenAPI spec.

    python -m mcp_workflow_builder.server            # stdio, acting as the first tenant
"""
from __future__ import annotations

import json
from typing import Any

import jsonschema
import mcp.types as types
from mcp.server.lowlevel import Server

from .backend import ApiError, Backend
from .data import ACCOUNTS, SPEC
from .tools import tools_from_spec


def build_server(backend: Backend, account: str = "acct_a", *, dry_run: bool = False) -> Server:
    acct = ACCOUNTS[account]
    tenant = acct.get("tenant", account)
    defs = {t["name"]: t for t in tools_from_spec(SPEC)}
    server = Server("rental-ops-mcp")

    @server.list_tools()
    async def _list() -> list[types.Tool]:
        return [types.Tool(name=t["name"], description=t["description"], inputSchema=t["inputSchema"],
                           annotations=types.ToolAnnotations(readOnlyHint=not t["write"]))
                for t in defs.values()]

    @server.call_tool(validate_input=False)
    async def _call(name: str, arguments: dict[str, Any]) -> list[types.TextContent]:
        if name not in defs:
            raise ValueError(f"unknown tool {name}")
        try:
            jsonschema.validate(arguments, defs[name]["inputSchema"])
            out = backend.call(name, arguments, tenant, acct["scopes"], dry_run=dry_run)
        except jsonschema.ValidationError as e:
            raise ValueError(f"422 {e.message}") from e
        except ApiError as e:
            raise ValueError(f"{e.status} {e.message}") from e
        return [types.TextContent(type="text", text=json.dumps(out))]

    return server


def main() -> None:
    import anyio
    from mcp.server.stdio import stdio_server

    server = build_server(Backend())

    async def run() -> None:
        async with stdio_server() as (r, w):
            await server.run(r, w, server.create_initialization_options())

    anyio.run(run)


if __name__ == "__main__":
    main()
