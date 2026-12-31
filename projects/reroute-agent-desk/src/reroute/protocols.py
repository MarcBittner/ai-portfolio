"""A read-only subset of MCP (JSON-RPC tools) and of A2A (agent card, message/send)."""
from . import agent
from .retrieval import search
from .world import DOCS, PORTS, SHIPMENTS, missing

TOOLS = {
    "find_shipment": ("Cargo class, port, consignee and due date of a shipment", "shipment"),
    "check_port": ("Whether a port can take a shipment's cargo class, with the missing capabilities", "shipment port"),
    "search_documents": ("Hybrid search over notices, tariffs and procedures", "query"),
}


def _tool(name: str, args: dict) -> dict:
    if name == "find_shipment":
        return SHIPMENTS[args["shipment"]]
    if name == "check_port":
        gaps = missing(SHIPMENTS[args["shipment"]]["cargo"], args["port"])
        return {"port": args["port"], "allowed": not gaps, "missing": gaps, "capabilities": PORTS[args["port"]]["capabilities"]}
    return {"hits": [{"id": d, "score": s, "text": DOCS[d], "untrusted": bool(agent.INJECTION.search(DOCS[d]))}
                     for d, s in search(str(args["query"])[:200], 3)]}


def mcp(req: dict) -> dict:
    rid, method, params = req.get("id"), req.get("method"), req.get("params") or {}

    def ok(result):
        return {"jsonrpc": "2.0", "id": rid, "result": result}

    def err(code, message):
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}

    if method == "initialize":
        return ok({"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "reroute-desk", "version": "0.1.0"}})
    if method == "tools/list":
        return ok({"tools": [{"name": n, "description": d, "inputSchema": {
            "type": "object", "properties": {a: {"type": "string"} for a in args.split()}, "required": args.split()}}
            for n, (d, args) in TOOLS.items()]})
    if method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        if name not in TOOLS:
            return err(-32602, "unknown tool")
        try:
            out = _tool(name, args)
        except (KeyError, TypeError):
            return err(-32602, "unknown or missing argument")
        return ok({"content": [{"type": "text", "text": str(out)}], "structuredContent": out})
    return err(-32601, "method not found")


def agent_card(url: str) -> dict:
    return {"name": "Cargo reroute desk", "description": "Plans diversions around a closed port. Never sends an order without a person.",
            "url": f"{url}a2a", "version": "0.1.0", "protocolVersion": "0.3.0", "capabilities": {"streaming": False},
            "defaultInputModes": ["text/plain"], "defaultOutputModes": ["text/plain"],
            "skills": [{"id": "plan-reroute", "name": "Plan a reroute", "description": "Proposes a port that meets the cargo's rules",
                        "tags": ["logistics"]}]}


def a2a(req: dict) -> dict:
    rid = req.get("id")
    try:
        if req.get("method") != "message/send":
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "method not found"}}
        text = " ".join(p["text"] for p in req["params"]["message"]["parts"] if p.get("kind") == "text")
    except (KeyError, TypeError, AttributeError):
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32602, "message": "params.message.parts is required"}}
    s = agent.ask(text)
    waiting = s["next"] == "approve"
    return {"jsonrpc": "2.0", "id": rid, "result": {
        "kind": "task", "id": f"task-{rid}", "status": {"state": "input-required" if waiting else "completed"},
        "artifacts": [{"artifactId": "answer", "parts": [{"kind": "text", "text": s.get("answer", "")}]}]}}
