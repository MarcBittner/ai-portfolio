"""MCP server: the tools bound to the process-wide store.

    python -m signalmcp.server --transport http   # streamable HTTP on :8000/mcp
"""

import argparse
import inspect
from functools import wraps

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from signalmcp import tools
from signalmcp.state import STATE

MAX_BODY = 64 * 1024


def _bound(fn):
    @wraps(fn)
    def inner(*args, **kwargs):
        return fn(STATE.store, *args, **kwargs)

    sig = inspect.signature(fn)
    params = list(sig.parameters.values())[1:]
    inner.__signature__ = sig.replace(parameters=params)
    inner.__annotations__ = {p.name: p.annotation for p in params} | {
        "return": sig.return_annotation}
    return inner


TOOL_FUNCS = (tools.search_posts, tools.topic_trend, tools.compare_brands,
              tools.get_post, tools.ingest_status)


def build_server(**settings) -> FastMCP:
    server = FastMCP(
        "social-signal-mcp",
        instructions="Read-only access to normalised social posts about three tracked brands: "
        "search, daily trend with spike flags, brand comparison, single post, pipeline status. "
        "Every result carries as_of; results are capped at 10 posts.",
        max_request_body_size=MAX_BODY, log_level="WARNING",
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
        **settings)
    for fn in TOOL_FUNCS:
        server.add_tool(_bound(fn), name=fn.__name__, description=fn.__doc__)
    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="signalmcp.server")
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
