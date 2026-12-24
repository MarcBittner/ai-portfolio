"""A small Model Context Protocol server over HTTP: JSON-RPC in, one JSON reply out."""
import json

from . import semantic

PROTOCOL = "2025-06-18"
# Public tokens for invented data; a real deployment would issue one per user.
TOKENS = {"demo-operations": "ops", "demo-aster": "lab_aster", "demo-support": "support"}
FILTER_PROPS = {key: {"type": "string", "enum": list(values)} for key, values in semantic.FILTERS.items()}
TOOLS = [
    {"name": "list_metrics", "description": "The defined numbers this caller may read, and what each means.",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "query_metric", "description": "One defined number, split and filtered. No free SQL.",
     "inputSchema": {"type": "object", "required": ["metric"], "properties": {
         "metric": {"type": "string", "enum": list(semantic.METRICS)},
         "split": {"type": "string", "enum": list(semantic.SPLITS)},
         "weeks": {"type": "integer", "enum": list(semantic.PERIODS)}, **FILTER_PROPS}}},
    {"name": "search_tickets", "description": "Search support ticket notes.",
     "inputSchema": {"type": "object", "required": ["query"], "properties": {
         "query": {"type": "string"}, "lab": FILTER_PROPS["lab"], "supplier": FILTER_PROPS["supplier"]}}},
]


def call_tool(warehouse, role, name, args):
    if name == "list_metrics":
        allowed = semantic.ROLES[role]["metrics"]
        return {k: m["means"] for k, m in semantic.METRICS.items() if allowed == "all" or k in allowed}
    filters = {k: args.get(k) for k in semantic.FILTERS}
    if name == "query_metric":
        return semantic.query(warehouse, role, args.get("metric"), args.get("split", "week"),
                              args.get("weeks", 4), filters)
    if name == "search_tickets":
        return semantic.search_tickets(warehouse, role, str(args.get("query", ""))[:200], filters)
    raise ValueError(f"unknown tool: {name}")


def handle(warehouse, role, message):
    """Returns the JSON-RPC reply, or None for a notification."""
    if not isinstance(message, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "send one request object"}}
    method, params, ident = message.get("method"), message.get("params") or {}, message.get("id")
    if ident is None:
        return None

    def reply(**body):
        return {"jsonrpc": "2.0", "id": ident, **body}

    if method == "initialize":
        return reply(result={"protocolVersion": params.get("protocolVersion") or PROTOCOL,
                             "capabilities": {"tools": {}},
                             "serverInfo": {"name": "purchasing-answers-desk", "version": "0.1.0"}})
    if method == "ping":
        return reply(result={})
    if method == "tools/list":
        return reply(result={"tools": TOOLS})
    if method == "tools/call":
        try:
            found = call_tool(warehouse, role, params.get("name"), params.get("arguments") or {})
            return reply(result={"content": [{"type": "text", "text": json.dumps(found)}], "isError": False})
        except (semantic.Denied, ValueError, TypeError) as error:
            return reply(result={"content": [{"type": "text", "text": str(error)}], "isError": True})
    return reply(error={"code": -32601, "message": "method not found"})
