"""Read-only Model Context Protocol tools (JSON-RPC over HTTP) with the same field limits as the agent."""

import json

from . import policy, systems

_RID = {"type": "object", "properties": {"request_id": {"type": "string"}}, "required": ["request_id"]}
TOOLS = [
    {"name": "get_eligibility", "description": "Coverage for a request, minimum fields", "inputSchema": _RID},
    {"name": "get_clinical_note", "description": "The note for a request, minimum fields", "inputSchema": _RID},
    {"name": "search_policy", "description": "Medical policy sections in effect",
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
]
_SYSTEM = {"get_eligibility": "eligibility", "get_clinical_note": "ehr"}


def handle(desk, message):
    mid, method = message.get("id"), message.get("method")
    params = message.get("params") if isinstance(message.get("params"), dict) else {}

    def ok(result):
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def error(code, text):
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": text}}

    if method == "initialize":
        return ok({"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                   "serverInfo": {"name": "um-golive-desk", "version": "0.1.0"}})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method != "tools/call":
        return error(-32601, "method not found")
    name, args = params.get("name"), params.get("arguments") or {}
    if not isinstance(args, dict):
        return error(-32602, "arguments: must be an object")
    if name == "search_policy":
        found = policy.search(str(args.get("query", ""))[:200])
        data = [{k: s[k] for k in ("id", "title", "text")} for s in found[:3]]
    elif name in _SYSTEM:
        case = systems.REQUESTS.get(str(args.get("request_id")))
        if not case:
            return error(-32602, "request_id: there is no such request")
        system = _SYSTEM[name]
        if system in desk.down:
            return ok({"content": [{"type": "text", "text": f"{system} did not answer"}], "isError": True})
        data = systems.view(system, case[system])[0]
        desk.log("mcp client", name, args["request_id"], f"{len(data)} fields")
    else:
        return error(-32602, "name: there is no such tool")
    return ok({"content": [{"type": "text", "text": json.dumps(data)}], "isError": False})
