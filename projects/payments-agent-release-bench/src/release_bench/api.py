import json
import re
import time
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import data, gate, harness, llm

app = FastAPI(title="Payments agent release bench", docs_url=None, redoc_url=None)
PAGE = Path(__file__).parent / "static" / "index.html"


class Ask(BaseModel):
    question: str = Field(min_length=1, max_length=300)
    remembered: str | None = Field(None, max_length=10)
    config: harness.Config = Field(default_factory=harness.Config)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def page():
    return PAGE.read_text(encoding="utf-8")


@app.get("/api/meta")
def meta():
    return {"today": data.TODAY.isoformat(),
            "merchants": {k: v["name"] for k, v in data.MERCHANTS.items()},
            "skills": {k: v[0] for k, v in harness.SKILLS.items()}}


@app.post("/api/ask")
def ask(body: Ask):
    return harness.run(body.question, body.remembered, body.config)


@app.post("/api/release")
def release(config: harness.Config):
    return gate.release(config)


def figures(text: str) -> set[str]:
    """Ids, codes and amounts: the things a reply must not make up."""
    found = re.findall(r"(?:pay|po|dp)_\d+|R\d{2}\b|\$\s?\d[\d,]*(?:\.\d+)?", text)
    return {f.replace(" ", "").replace(",", "").removesuffix(".00") for f in found}


@app.post("/api/model")
def model_reply(body: Ask, request: Request):
    """The same run, with a model wording the reply. The reply is used only if code can trace its figures."""
    r = harness.run(body.question, body.remembered, body.config)
    started = time.perf_counter()
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    try:
        text, label = llm.chat(r["prompt"], f"Word this finding for the merchant in two sentences: {r['answer']}",
                               visitor=visitor, max_tokens=200, timeout=20)
    except llm.GatewayError as e:
        return {"used": False, "reason": str(e), "reply": r["answer"], "model": "none (rules answer)"}
    ms = round((time.perf_counter() - started) * 1000)
    unknown = sorted(figures(text) - figures(r["prompt"] + r["answer"]))
    if unknown:
        return {"used": False, "reason": f"the model wrote figures no tool returned: {', '.join(unknown)}",
                "reply": r["answer"], "model": label, "ms": ms, "draft": text}
    return {"used": True, "reply": text, "model": label, "ms": ms}


def rpc_tools():
    out = []
    for name, about in harness.READ_TOOLS.items():
        key = "topic" if name == "search_knowledge" else "merchant"
        out.append({"name": name, "description": about, "inputSchema": {
            "type": "object", "properties": {key: {"type": "string"}}, "required": [key]}})
    return out


@app.post("/mcp")
async def mcp(request: Request):
    """Model Context Protocol over plain HTTP, read tools only, for a client's own agent."""
    def error(i, code, message):
        return {"jsonrpc": "2.0", "id": i, "error": {"code": code, "message": message}}
    raw = await request.body()
    try:
        msg = json.loads(raw[:4000])
        method, i = msg["method"], msg.get("id")
        params = msg.get("params") or {}
        if not isinstance(params, dict):
            raise TypeError
    except (ValueError, KeyError, TypeError):
        return error(None, -32700, "not a JSON-RPC request")
    if i is None:
        return Response(status_code=202)
    if method == "initialize":
        result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                  "serverInfo": {"name": "payments-read", "version": "1.0"}}
    elif method == "tools/list":
        result = {"tools": rpc_tools()}
    elif method == "tools/call":
        name, args = params.get("name"), params.get("arguments") or {}
        if name == "create_refund":
            return error(i, -32001, "refunds need a person's approval and are not offered to agents")
        if name not in harness.READ_TOOLS or not isinstance(args, dict):
            return error(i, -32602, "unknown tool or arguments")
        try:
            out = harness.call_tool(name, str(args.get("merchant", "")), harness.Config(),
                                    topic=str(args.get("topic", "")))
        except KeyError:
            return error(i, -32602, "unknown merchant")
        result = {"content": [{"type": "text", "text": json.dumps(out)}], "isError": False}
    else:
        return error(i, -32601, "method not found")
    return {"jsonrpc": "2.0", "id": i, "result": result}
