import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import gate
from .data import FEATURES, MODELS, PRODUCTS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="SaaS AI release desk")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

# Shared by all visitors and reset on restart.
state: dict[str, dict] = {}


def reset() -> None:
    state.clear()
    for f in FEATURES:
        state[f["id"]] = {"stage": f["stage"], "model": f["model"], "requests": f["requests"]}


reset()


class Choice(BaseModel):
    model: str
    requests: int = Field(ge=1, le=10_000_000)


def find(feature_id: str) -> dict:
    for f in FEATURES:
        if f["id"] == feature_id:
            return f
    raise HTTPException(404, "No such feature")


def check(choice: Choice) -> None:
    if choice.model not in MODELS:
        raise HTTPException(422, "Unknown model")


def row(f: dict) -> dict:
    s = state[f["id"]]
    result = gate.run(f, s["model"], s["requests"])
    return {"id": f["id"], "name": f["name"], "product": PRODUCTS[f["product"]], "quarter": f["quarter"],
            "outcome": f["outcome"], "budget": f["budget"], **s, "cost": result["cost"], "passed": result["passed"],
            "failing": [c["name"] for c in result["checks"] if not c["ok"]]}


def portfolio() -> dict:
    rows = [row(f) for f in FEATURES]
    live = [r for r in rows if r["stage"] == "Live"]
    return {"features": rows, "models": {k: v["label"] for k, v in MODELS.items()},
            "totals": {"live": len(live), "features": len(rows), "ready": sum(r["passed"] for r in rows),
                       "live_cost": round(sum(r["cost"] for r in live), 2),
                       "planned_cost": round(sum(r["cost"] for r in rows), 2),
                       "budget": sum(r["budget"] for r in rows)}}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/portfolio")
def get_portfolio():
    return portfolio()


@app.post("/api/features/{feature_id}/gate")
def run_gate(feature_id: str, choice: Choice):
    check(choice)
    return gate.run(find(feature_id), choice.model, choice.requests)


@app.post("/api/features/{feature_id}/release")
def release(feature_id: str, choice: Choice):
    check(choice)
    f = find(feature_id)
    result = gate.run(f, choice.model, choice.requests)
    if not result["passed"]:
        failing = ", ".join(c["name"] for c in result["checks"] if not c["ok"])
        raise HTTPException(409, f"Release blocked: {failing}")
    state[feature_id] = {"stage": "Live", "model": choice.model, "requests": choice.requests}
    return portfolio()


@app.post("/api/reset")
def do_reset():
    reset()
    return portfolio()


@app.get("/api/update")
def executive_update():
    p = portfolio()
    t = p["totals"]
    lines = [f"AI update: {t['live']} of {t['features']} features are live.",
             (f"Model spend is ${t['live_cost']:,.0f} a month for live features; all {t['features']} together would be "
              f"${t['planned_cost']:,.0f} against ${t['budget']:,} budgeted.")]
    for r in p["features"]:
        status = "passes the gate" if r["passed"] else "blocked on " + ", ".join(r["failing"]).lower()
        lines.append(f"{r['quarter']} {r['name']} ({r['stage'].lower()}): {status}. Goal: {r['outcome']}.")
    return {"text": "\n".join(lines)}


TOOLS = [
    {"name": "list_ai_features", "description": "AI features across the products with stage, cost and gate result",
     "inputSchema": {"type": "object", "properties": {}}},
    {"name": "check_release_gate", "description": "Run the release gate for one feature at its current model",
     "inputSchema": {"type": "object", "properties": {"feature_id": {"type": "string"}}, "required": ["feature_id"]}},
]


@app.post("/mcp")
async def mcp(request: Request):
    """Read-only Model Context Protocol server: stateless JSON-RPC over HTTP."""
    try:
        msg = json.loads(await request.body())
        method, mid = msg["method"], msg.get("id")
    except (ValueError, KeyError, TypeError, AttributeError):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid request"}}
    if mid is None:
        return Response(status_code=202)

    def ok(result):
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def error(code, message):
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}

    if method == "initialize":
        return ok({"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                   "serverInfo": {"name": "saas-ai-release-desk", "version": "0.1.0"}})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        params = msg.get("params") or {}
        if params.get("name") == "list_ai_features":
            data = portfolio()["features"]
        elif params.get("name") == "check_release_gate":
            fid = (params.get("arguments") or {}).get("feature_id")
            if fid not in state:
                return error(-32602, "Unknown feature_id")
            data = gate.run(find(fid), state[fid]["model"], state[fid]["requests"])
        else:
            return error(-32602, "Unknown tool")
        return ok({"content": [{"type": "text", "text": json.dumps(data)}]})
    return error(-32601, "Method not found")
