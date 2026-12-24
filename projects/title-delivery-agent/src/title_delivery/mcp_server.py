"""MCP server over stdio. Read tools plus event intake; approval stays in the web screen."""

from mcp.server.fastmcp import FastMCP

from . import tools
from .service import DESK

server = FastMCP("title-delivery")


@server.tool()
def check_package(title_id: str) -> dict:
    """Audio, captions, artwork and transcode state of one title's delivery package."""
    return tools.check_package(DESK.titles, title_id)


@server.tool()
def check_rights(title_id: str) -> dict:
    """Territories the title is scheduled for but not licensed in."""
    return tools.check_rights(DESK.titles, title_id)


@server.tool()
def report_delivery_event(event_id: str, title_id: str, kind: str, detail: str) -> dict:
    """Send a delivery event to the agent. A repeated event_id is ignored."""
    event = {"event_id": event_id, "title_id": title_id, "kind": kind, "detail": detail}
    run = DESK.ingest(event)
    return {"status": run["status"], "action": run["action"], "policy": run["policy"]}


if __name__ == "__main__":
    server.run()
