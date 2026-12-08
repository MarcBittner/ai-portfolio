"""HTTP API, MCP endpoint and the single-page UI."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response

from desktop_sandbox import __version__, agent, llm, world
from desktop_sandbox.eval import run_eval
from desktop_sandbox.service import Conflict, NotFound, Service

STATIC = Path(__file__).parent / "static"
svc = Service()
app = FastAPI(title="computer-use-desktop-sandbox", version=__version__)
_eval_cache: dict = {}


@app.exception_handler(NotFound)
async def _nf(_r: Request, e: NotFound) -> JSONResponse:
    return JSONResponse({"detail": f"not found: {e}"}, status_code=404)


@app.exception_handler(Conflict)
async def _cf(_r: Request, e: Conflict) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, status_code=409)


@app.exception_handler(ValueError)
async def _ve(_r: Request, e: ValueError) -> JSONResponse:
    return JSONResponse({"detail": str(e)}, status_code=422)


def visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "screens": len(svc.screens),
            "llm_gateway": llm.configured()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/meta")
def meta() -> dict:
    return {"variants": list(world.VARIANTS), "llm_gateway": llm.configured(),
            "goals": [{"id": k, "text": v["text"]} for k, v in agent.GOALS.items()]}


@app.post("/api/screens")
def create_screen(body: dict = Body(default_factory=dict)) -> dict:
    s = svc.create_screen(body.get("workspace", "anon"), body.get("mode", "persistent"), body.get("variant", "base"))
    return svc.screen_view(s)


@app.get("/api/screens/{sid}")
def get_screen(sid: str) -> dict:
    return svc.screen_view(svc.screen(sid))


@app.get("/api/screens/{sid}/screenshot.svg")
def screenshot(sid: str) -> Response:
    s = svc.screen(sid)
    return Response(world.svg(s.state, s.variant), media_type="image/svg+xml", headers={"cache-control": "no-store"})


@app.delete("/api/screens/{sid}")
def delete_screen(sid: str) -> dict:
    svc.destroy(sid)
    return {"deleted": sid}


@app.post("/api/screens/{sid}/restart")
def restart(sid: str) -> dict:
    return svc.screen_view(svc.restart(sid))


@app.post("/api/screens/{sid}/variant")
def variant(sid: str, body: dict = Body(...)) -> dict:
    return svc.screen_view(svc.set_variant(sid, body.get("variant", "")))


@app.post("/api/screens/{sid}/takeover")
def takeover(sid: str) -> dict:
    return svc.screen_view(svc.set_controller(sid, "human"))


@app.post("/api/screens/{sid}/resume")
def resume(sid: str) -> dict:
    return svc.screen_view(svc.set_controller(sid, "agent"))


@app.post("/api/screens/{sid}/act")
def act(sid: str, body: dict = Body(...)) -> dict:
    action = {k: body[k] for k in ("type", "x", "y", "text", "submit") if k in body}
    res = svc.act(sid, action, body.get("as", "agent"))
    return {"result": res, "screen": svc.screen_view(svc.screen(sid))}


@app.post("/api/runs")
def start_run(request: Request, body: dict = Body(...)) -> dict:
    run = svc.start_run(body["screen_id"], str(body.get("goal", ""))[:200], bool(body.get("use_llm")),
                        bool(body.get("use_cache", True)), bool(body.get("heal", True)), visitor(request))
    return run.view()


@app.post("/api/runs/{rid}/step")
def step(rid: str) -> dict:
    return svc.step_run(rid).view()


@app.get("/api/runs/{rid}")
def get_run(rid: str) -> dict:
    try:
        return svc.runs[rid].view()
    except KeyError:
        raise HTTPException(404, "unknown run") from None


@app.get("/api/cache")
def get_cache(workspace: str = "anon") -> list[dict]:
    return svc.cache_view(workspace)


@app.delete("/api/cache")
def clear_cache(workspace: str = "anon") -> dict:
    return {"cleared": svc.clear_cache(workspace)}


@app.get("/api/eval")
def eval_report() -> dict:
    if "r" not in _eval_cache:
        _eval_cache["r"] = run_eval()
    return _eval_cache["r"]


MCP_TOOLS = [
    ("screen_create", "Create a desktop screen (persistent or disposable).",
     {"mode": {"type": "string", "enum": ["persistent", "disposable"]}, "variant": {"type": "string"}}, []),
    ("screen_state", "Accessibility tree, page and files of a screen.", {"screen_id": {"type": "string"}}, ["screen_id"]),
    ("screen_screenshot", "SVG screenshot of a screen.", {"screen_id": {"type": "string"}}, ["screen_id"]),
    ("screen_click", "Click at x,y.", {"screen_id": {"type": "string"}, "x": {"type": "number"}, "y": {"type": "number"}},
     ["screen_id", "x", "y"]),
    ("screen_type", "Type into the focused element; submit presses Enter in the terminal.",
     {"screen_id": {"type": "string"}, "text": {"type": "string"}, "submit": {"type": "boolean"}}, ["screen_id", "text"]),
    ("screen_takeover", "Hand the screen to a human (agent input is refused).", {"screen_id": {"type": "string"}}, ["screen_id"]),
    ("screen_resume", "Give the screen back to the agent.", {"screen_id": {"type": "string"}}, ["screen_id"]),
    ("screen_restart", "Power-cycle: persistent keeps disk and logins, disposable resets.", {"screen_id": {"type": "string"}},
     ["screen_id"]),
    ("screen_destroy", "Delete a screen.", {"screen_id": {"type": "string"}}, ["screen_id"]),
]


def _tool(name: str, a: dict) -> dict:
    sid = a.get("screen_id", "")
    if name == "screen_create":
        return svc.screen_view(svc.create_screen("mcp", a.get("mode", "persistent"), a.get("variant", "base")))
    if name == "screen_state":
        return svc.screen_view(svc.screen(sid))
    if name == "screen_screenshot":
        s = svc.screen(sid)
        return {"mime": "image/svg+xml", "svg": world.svg(s.state, s.variant)}
    if name == "screen_click":
        return svc.act(sid, {"type": "click", "x": a["x"], "y": a["y"]}, "agent")
    if name == "screen_type":
        return svc.act(sid, {"type": "type", "text": a["text"], "submit": bool(a.get("submit"))}, "agent")
    if name == "screen_takeover":
        return svc.screen_view(svc.set_controller(sid, "human"))
    if name == "screen_resume":
        return svc.screen_view(svc.set_controller(sid, "agent"))
    if name == "screen_restart":
        return svc.screen_view(svc.restart(sid))
    if name == "screen_destroy":
        svc.destroy(sid)
        return {"deleted": sid}
    raise ValueError(f"unknown tool {name}")


@app.post("/mcp")
async def mcp(request: Request) -> Response:
    """Minimal MCP over streamable HTTP: JSON-RPC 2.0, one POST per message."""
    try:
        msg = await request.json()
    except json.JSONDecodeError:
        return JSONResponse({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}, 400)
    mid, method, params = msg.get("id"), msg.get("method", ""), msg.get("params") or {}
    if mid is None:
        return Response(status_code=202)

    def ok(result: dict) -> JSONResponse:
        return JSONResponse({"jsonrpc": "2.0", "id": mid, "result": result})

    def err(code: int, text: str) -> JSONResponse:
        return JSONResponse({"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": text}})

    if method == "initialize":
        return ok({"protocolVersion": "2025-03-26", "capabilities": {"tools": {}},
                   "serverInfo": {"name": "desktop-sandbox", "version": __version__}})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": [{"name": n, "description": d, "inputSchema": {"type": "object", "properties": p, "required": r}}
                             for n, d, p, r in MCP_TOOLS]})
    if method == "tools/call":
        name = params.get("name", "")
        if name not in {t[0] for t in MCP_TOOLS}:
            return err(-32602, f"unknown tool {name}")
        try:
            out = _tool(name, params.get("arguments") or {})
            return ok({"content": [{"type": "text", "text": json.dumps(out)}], "isError": False})
        except (NotFound, Conflict, ValueError, KeyError) as e:
            return ok({"content": [{"type": "text", "text": f"{type(e).__name__}: {e}"}], "isError": True})
    return err(-32601, f"method not found: {method}")
