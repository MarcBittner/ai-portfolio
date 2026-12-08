"""A real MCP server (official SDK) bound to one run: one user, one scope set.

It lists only the tools the session's scopes allow and refuses the rest at call time, so a
model that names a tool it was never shown still gets nothing. Side-effecting calls go
through the run's effect ledger, keyed by (run, tool, arguments): a replay after a crash
returns the stored result and does not act twice.
"""

import hashlib
import json

import mcp.types as types
from jsonschema import validate
from mcp.server.lowlevel import Server

from tool_agent.tools import TOOLS, Ctx, visible_tools


def effect_key(run_id: str, tool: str, args: dict) -> str:
    canon = json.dumps(args, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(f"{run_id}|{tool}|{canon}".encode()).hexdigest()[:16]


class Calls:
    """Side channel from the in-process server back to the runtime."""

    def __init__(self) -> None:
        self.replayed = False


def build_server(ctx: Ctx, scopes: list[str], run_id: str, *, enforce_scopes: bool = True,
                 dedupe: bool = True, calls: Calls | None = None) -> Server:
    server = Server("assistant-tools")
    calls = calls if calls is not None else Calls()

    def allowed():
        return list(TOOLS.values()) if not enforce_scopes else visible_tools(scopes)

    @server.list_tools()
    async def _list() -> list[types.Tool]:
        return [types.Tool(name=t.name, description=t.description, inputSchema=t.schema)
                for t in allowed()]

    @server.call_tool(validate_input=False)
    async def _call(name: str, arguments: dict) -> list[types.TextContent]:
        spec = next((t for t in allowed() if t.name == name), None)
        if spec is None:
            raise ValueError(f"tool {name!r} is not granted to this session")
        validate(arguments, spec.schema)
        if spec.effectful:
            result, calls.replayed = ctx.store.effect_once(
                run_id, effect_key(run_id, name, arguments),
                lambda: spec.handler(ctx, arguments), dedupe,
                {"tool": name, "args": arguments})
        else:
            calls.replayed = False
            result = spec.handler(ctx, arguments)
        return [types.TextContent(type="text", text=json.dumps(result))]

    server.calls = calls  # type: ignore[attr-defined]
    return server
