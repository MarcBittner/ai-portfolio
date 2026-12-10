"""The agent's tools, also served over MCP (JSON-RPC). The one write tool is refused without a named approver."""
from __future__ import annotations

import json
from dataclasses import asdict

from .books import BY_ID


def _spec(name: str, description: str, write: bool = False, extra: dict | None = None) -> dict:
    props = {"task_id": {"type": "string"}, **(extra or {})}
    return {"name": name, "description": description,
            "inputSchema": {"type": "object", "properties": props, "required": list(props), "additionalProperties": False},
            "annotations": {"readOnlyHint": not write, "destructiveHint": write}}


SPECS = [
    _spec("read_bank_statement", "Read the month's bank statement lines. Each line has an id to cite."),
    _spec("read_ledger", "Read the cash account in the general ledger. Each line has an id to cite."),
    _spec("read_trial_balance", "Read trial balance rows. Each row has an id to cite."),
    _spec("post_journal_entry", "Post an entry to the client's books. Always needs a named person's approval.", True,
          {"line_id": {"type": "string"}, "account": {"type": "string"}}),
]
NAMES = {s["name"] for s in SPECS}


def call(name: str, args: dict, approver: str = "") -> dict:
    task = BY_ID.get(str(args.get("task_id")))
    if name not in NAMES or task is None:
        raise KeyError(name)
    if name == "read_bank_statement":
        return {"opening_cents": task.opening_cents, "lines": [asdict(x) for x in task.bank]}
    if name == "read_ledger":
        return {"opening_cents": task.opening_cents, "lines": [asdict(x) for x in task.ledger]}
    if name == "read_trial_balance":
        return {"rows": {k: {"label": v[0], "cents": v[1]} for k, v in task.trial_balance.items()}}
    if not approver.strip():
        raise PermissionError("posting to the books needs a named approver")
    return {"posted": False, "sandbox": True, "approved_by": approver.strip(), "line_id": args.get("line_id")}


def mcp(message: dict) -> dict | None:
    method, mid = message.get("method"), message.get("id")
    if mid is None:
        return None
    ok = {"jsonrpc": "2.0", "id": mid}
    if method == "initialize":
        return {**ok, "result": {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                                 "serverInfo": {"name": "month-end-close-tools", "version": "0.1.0"}}}
    if method == "tools/list":
        return {**ok, "result": {"tools": SPECS}}
    if method == "tools/call":
        p = message.get("params") or {}
        try:
            data = call(p.get("name", ""), p.get("arguments") or {})
        except KeyError:
            return {**ok, "error": {"code": -32602, "message": "unknown tool or task"}}
        except PermissionError as e:
            return {**ok, "result": {"isError": True, "content": [{"type": "text", "text": str(e)}]}}
        return {**ok, "result": {"isError": False, "structuredContent": data, "content": [{"type": "text", "text": json.dumps(data)}]}}
    return {**ok, "error": {"code": -32601, "message": "method not found"}}
