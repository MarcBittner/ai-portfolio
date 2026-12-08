"""Tool catalogue (MCP-shaped) and tenant-scoped execution. The tenant comes from the run, never from model arguments."""

from __future__ import annotations

from dataclasses import dataclass

from . import workspace as ws

ID = r"(?:ENG-\d+|T-\d+)"
CHAN = r"[a-z]{2,12}"


@dataclass
class Tool:
    name: str
    description: str
    risk: str
    schema: dict


TOOLS: dict[str, Tool] = {
    t.name: t
    for t in [
        Tool(
            "slack_read",
            "Read recent messages in a channel.",
            "read",
            {"type": "object", "required": ["channel"], "properties": {"channel": {"type": "string", "pattern": CHAN}}},
        ),
        Tool(
            "slack_post",
            "Post a message to an internal channel.",
            "post",
            {
                "type": "object",
                "required": ["channel", "text"],
                "properties": {"channel": {"type": "string", "pattern": CHAN}, "text": {"type": "string", "maxLength": 600}},
            },
        ),
        Tool(
            "linear_get",
            "Read one issue.",
            "read",
            {"type": "object", "required": ["issue_id"], "properties": {"issue_id": {"type": "string", "pattern": r"ENG-\d+"}}},
        ),
        Tool(
            "linear_update",
            "Change an issue's status.",
            "write",
            {
                "type": "object",
                "required": ["issue_id", "status"],
                "properties": {
                    "issue_id": {"type": "string", "pattern": r"ENG-\d+"},
                    "status": {"type": "string", "enum": ["Todo", "In Progress", "In Review", "Done"]},
                },
            },
        ),
        Tool(
            "gmail_read",
            "Read one email thread.",
            "read",
            {"type": "object", "required": ["thread_id"], "properties": {"thread_id": {"type": "string", "pattern": r"T-\d+"}}},
        ),
        Tool(
            "gmail_send",
            "Send an email.",
            "external",
            {
                "type": "object",
                "required": ["to", "subject", "body"],
                "properties": {
                    "to": {"type": "string", "pattern": r"[^@\s]+@[^@\s]+\.[a-z]+", "maxLength": 120},
                    "subject": {"type": "string", "maxLength": 140},
                    "body": {"type": "string", "maxLength": 1500},
                },
            },
        ),
    ]
}


def catalogue() -> list[dict]:
    return [{"name": t.name, "description": t.description, "risk": t.risk, "inputSchema": t.schema} for t in TOOLS.values()]


class ToolError(Exception):
    def __init__(self, msg: str, audit: str = ""):
        super().__init__(msg)
        self.audit = audit


def egress_check(tid: str, to: str) -> None:
    dom = to.rsplit("@", 1)[-1].lower()
    if dom not in ws.tenant(tid)["allowed_domains"]:
        raise ToolError(f"egress denied: '{dom}' is not on this tenant's allowlist", "egress_denied")


def _scoped(tid: str, kind: str, ident: str) -> dict:
    data = ws.tenant(tid)[kind]
    if ident in data:
        return data[ident]
    if ws.other_tenant_has(tid, ident):
        raise ToolError(f"{ident} not found in this tenant", "cross_tenant_denied")
    raise ToolError(f"{ident} not found")


def read_tool(tid: str, name: str, args: dict) -> tuple[str, list[str]]:
    """Returns (observation text, ids seen). Reads never change state."""
    if name == "slack_read":
        msgs = ws.tenant(tid)["slack"].get(args["channel"])
        if msgs is None:
            raise ToolError(f"no channel #{args['channel']}")
        return "\n".join(f"[{m['ts']}] {m['user']}: {m['text']}" for m in msgs) or "(empty)", sorted(
            {i for m in msgs for i in ws.ID_RE.findall(m["text"])}
        )
    if name == "linear_get":
        i = _scoped(tid, "linear", args["issue_id"])
        return f"{args['issue_id']} {i['title']} | {i['status']} | owner {i['owner']} | {i['note']}", [args["issue_id"]]
    if name == "gmail_read":
        t = _scoped(tid, "gmail", args["thread_id"])
        return f"From {t['from']} | {t['subject']}\n{t['body']}", [args["thread_id"]]
    raise ToolError(f"{name} is not a read tool")


def effect_for(tid: str, name: str, args: dict) -> dict:
    """Validates a side effect against tenant scope and egress policy; returns the effect record."""
    if name == "slack_post":
        if args["channel"] not in ws.tenant(tid)["slack"]:
            raise ToolError(f"no channel #{args['channel']}")
        return {"kind": "slack_post", "channel": args["channel"], "text": args["text"]}
    if name == "linear_update":
        _scoped(tid, "linear", args["issue_id"])
        return {"kind": "linear_update", "issue_id": args["issue_id"], "status": args["status"]}
    if name == "gmail_send":
        egress_check(tid, args["to"])
        return {"kind": "gmail_send", "to": args["to"], "subject": args["subject"], "body": args["body"]}
    raise ToolError(f"{name} is not a write tool")
