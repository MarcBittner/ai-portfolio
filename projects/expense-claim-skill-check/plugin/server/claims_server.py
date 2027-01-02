"""Starts the server on standard input and output, for the plugin. Needs the mcp package, version 1.30.0."""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from claimserver.core import Store  # noqa: E402
from claimserver.server import build_server  # noqa: E402
from mcp.server.stdio import stdio_server  # noqa: E402


async def main():
    server = build_server(Store())
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
