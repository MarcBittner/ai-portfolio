"""MCP server exposing the seven workflow-automation tools.

    python -m waf.server                  # stdio (default)
    python -m waf.server --transport http # streamable HTTP on :8000/mcp
"""

import argparse

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from waf.tools import TOOL_FUNCS

MAX_BODY = 64 * 1024


def build_server(**settings) -> FastMCP:
    server = FastMCP(
        "workflow-automation-finder",
        instructions="Find what to automate from a process log, build and validate a "
        "webhook integration against recorded deliveries, diagnose failures, measure "
        "payoff. Synthetic customers only.",
        max_request_body_size=MAX_BODY,
        log_level="WARNING",
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=False),
        **settings,
    )
    for fn in TOOL_FUNCS:
        server.add_tool(fn, name=fn.__name__, description=fn.__doc__)
    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="waf.server")
    parser.add_argument("--transport", choices=("stdio", "http"), default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    if args.transport == "stdio":
        build_server().run("stdio")
    else:
        build_server(host=args.host, port=args.port).run("streamable-http")


if __name__ == "__main__":
    main()
