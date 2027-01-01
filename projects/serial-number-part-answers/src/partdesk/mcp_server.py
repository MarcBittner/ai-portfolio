"""An MCP server with four read-only tools over the parts REST API."""

import json
import os
from typing import Annotated
from urllib.parse import quote

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult, TextContent, ToolAnnotations
from pydantic import Field

from .catalog import MODELS, PART_TYPES

READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
Serial = Annotated[str, Field(max_length=20, description="Serial number from the nameplate, such as WR4-0417")]
Number = Annotated[str, Field(max_length=20, description="Part number, such as WR-12345")]
Model = Annotated[str, Field(max_length=20, description=f"Machine model: {', '.join(MODELS)}")]
PartType = Annotated[str, Field(max_length=40, description=f"One of: {', '.join(PART_TYPES)}")]


def api_url() -> str:
    return os.environ.get("PARTS_API_URL") or f"http://127.0.0.1:{os.environ.get('PORT', '8080')}"


async def ask_api(path: str, **params: str) -> CallToolResult:
    try:
        async with httpx.AsyncClient(base_url=api_url(), timeout=5, trust_env=False) as client:
            response = await client.get(f"/api/v1{path}", params=params)
        body = response.json()
    except (httpx.HTTPError, ValueError):
        return error("The parts system did not answer.")
    if response.is_error:
        return error(body.get("error", f"The parts system answered {response.status_code}."))
    return CallToolResult(content=[TextContent(type="text", text=json.dumps(body))])


def error(message: str) -> CallToolResult:
    return CallToolResult(content=[TextContent(type="text", text=message)], isError=True)


def build_server() -> MCPServer:
    server = MCPServer("spare-parts", instructions="Read-only lookups in a spare parts catalog of made-up machines.")

    @server.tool(annotations=READ_ONLY, structured_output=False)
    async def check_serial(serial_number: Serial) -> CallToolResult:
        """Look up a serial number in the machine register. Returns the machine model."""
        return await ask_api(f"/machines/{quote(serial_number, safe='')}")

    @server.tool(annotations=READ_ONLY, structured_output=False)
    async def search_parts(model: Model, part_type: PartType) -> CallToolResult:
        """List every part number of one type for a machine model, old and current, with the serial
        range each one fits and the number that replaced it, if any."""
        return await ask_api("/parts", model=model, type=part_type)

    @server.tool(annotations=READ_ONLY, structured_output=False)
    async def get_part(part_number: Number) -> CallToolResult:
        """One part: its serial range and the number that replaced it, if any."""
        return await ask_api(f"/parts/{quote(part_number, safe='')}")

    @server.tool(annotations=READ_ONLY, structured_output=False)
    async def get_stock(part_number: Number) -> CallToolResult:
        """Units on hand and unit price in US dollars for one part number."""
        return await ask_api(f"/stock/{quote(part_number, safe='')}")

    return server
