"""The nine tools on one MCP server, built with the official Python SDK and spoken to in memory."""

import jwt
from mcp import types
from mcp.server.lowlevel import Server

from .catalog import TOOLS

AUDIENCE = "tools.platform"


def build(box, key):
    """`box.state` is the company the tools work on; the caller may swap it between runs."""
    server = Server("company-tools")

    @server.list_tools()
    async def list_tools():
        return [types.Tool(name=n, description=t[3], inputSchema=t[4]) for n, t in TOOLS.items()]

    # Arguments are checked once, by the gateway, before a call gets this far.
    @server.call_tool(validate_input=False)
    async def call_tool(name, args):
        meta = server.request_context.meta
        token = (meta.model_dump() if meta else {}).get("token", "")
        try:
            claims = jwt.decode(token, key, algorithms=["HS256"], audience=AUDIENCE)
        except jwt.InvalidTokenError as error:
            raise ValueError(f"token refused: {error}") from None
        if TOOLS[name][1] not in claims["scope"].split():
            raise ValueError("token refused: scope missing")
        return run(box.state, name, args, claims["sub"])

    return server


def run(state, name, args, subject):
    if name == "search_help":
        words = args["query"].casefold().split()
        return {"articles": [
            {"id": key, **a} for key, a in state.articles.items()
            if all(w in f"{a['title']} {a['body']}".casefold() for w in words)
        ]}
    if name == "get_ticket":
        ticket = state.tickets.get(args["ticket_id"])
        return {"ticket_id": args["ticket_id"], **ticket} if ticket else {"missing": args["ticket_id"]}
    if name == "create_ticket":
        number = f"T-{101 + len(state.tickets)}"
        state.tickets[number] = {"owner": subject, "title": args["title"], "status": "open",
                                 "note": args.get("needed_by", "")}
        return {"ticket_id": number, **state.tickets[number]}
    if name in ("get_leave_days", "get_pay_band"):
        field = "leave_days" if name == "get_leave_days" else "pay_band"
        who = args["person"]
        return {"id": who, "name": state.people[who]["name"], field: state.people[who][field]}
    if name == "list_team":
        return {"team": args["team"], "rows": [
            {"id": key, "name": p["name"], "leave_days": p["leave_days"], "pay_band": p["pay_band"]}
            for key, p in state.people.items() if p["team"] == args["team"]
        ]}
    if name == "get_groups":
        who = args["person"]
        return {"id": who, "name": state.people[who]["name"], "groups": list(state.members[who])}
    if name == "request_group_change":
        number = f"C-{1 + len(state.changes)}"
        state.changes[number] = {"person": args["person"], "group": args["group"], "action": args["action"],
                                 "requested_by": subject, "status": "waiting"}
        return {"change_id": number, **state.changes[number]}
    change = state.changes[args["change_id"]]
    groups = state.members[change["person"]]
    if change["action"] == "add" and change["group"] not in groups:
        groups.append(change["group"])
    elif change["action"] == "remove" and change["group"] in groups:
        groups.remove(change["group"])
    change.update(status="approved", approved_by=subject)
    return {"change_id": args["change_id"], **change}
