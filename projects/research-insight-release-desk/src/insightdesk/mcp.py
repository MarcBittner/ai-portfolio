"""A small Model Context Protocol server over HTTP: JSON-RPC, three read-only tools."""
import json

from . import answer, evals
from .retrieval import search

_QUESTION = {"type": "object", "properties": {"question": {"type": "string", "maxLength": 300}}, "required": ["question"]}
TOOLS = [
    {"name": "search_responses", "description": "Find study responses that match a question.", "inputSchema": _QUESTION},
    {"name": "ask_research", "description": "Answer a question from the study, citing response ids.", "inputSchema": _QUESTION},
    {"name": "release_verdict", "description": "Run the release check and return SHIP or HOLD with each rule.",
     "inputSchema": {"type": "object", "properties": {}}},
]


def call(name: str, args: dict, visitor: str) -> object:
    if name == "release_verdict":
        r = evals.release(visitor=visitor)
        return {"verdict": r["verdict"], "rules": r["rules"]}
    question = str(args.get("question", "")).strip()[:300]
    if not question:
        raise ValueError("question is required")
    if name == "search_responses":
        return [{"id": h["id"], "text": answer.checks.EMAIL.sub("[email removed]",
                 answer.checks.PHONE.sub("[phone removed]", h["text"]))} for h in search(question)]
    if name == "ask_research":
        out = answer.run(question, "hybrid", "v2", answer.ALL_GUARDS, visitor=visitor)
        return {"answer": out["answer"], "model": out["model"], "source": out["source"]}
    raise ValueError(f"unknown tool {name}")


def handle(msg: dict, visitor: str) -> dict | None:
    method, rid = msg.get("method"), msg.get("id")
    if rid is None:
        return None
    reply = {"jsonrpc": "2.0", "id": rid}
    if method == "initialize":
        reply["result"] = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                           "serverInfo": {"name": "research-insight-release-desk", "version": "1.0"}}
    elif method == "tools/list":
        reply["result"] = {"tools": TOOLS}
    elif method == "tools/call":
        params = msg.get("params") or {}
        try:
            result = call(params.get("name"), params.get("arguments") or {}, visitor)
            reply["result"] = {"content": [{"type": "text", "text": json.dumps(result)}], "isError": False}
        except ValueError as e:
            reply["result"] = {"content": [{"type": "text", "text": str(e)}], "isError": True}
    else:
        reply["error"] = {"code": -32601, "message": "method not found"}
    return reply
