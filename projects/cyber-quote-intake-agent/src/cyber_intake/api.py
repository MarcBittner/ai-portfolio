"""FastAPI service: the page, the run and approval endpoints, and the MCP server at /mcp."""

import secrets
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from cyber_intake import __version__, agent, evals, llm
from cyber_intake.cases import CASES
from cyber_intake.server import PERMISSIONS, build_server
from cyber_intake.store import Store

STATIC = Path(__file__).parent / "static"
MAX_BODY = 32 * 1024
MAX_SESSIONS = 200


class Session:
    def __init__(self):
        self.store = Store()
        self.runs: OrderedDict[str, dict] = OrderedDict()


class RunReq(BaseModel):
    case: str
    email: str | None = Field(default=None, max_length=4000)
    use_model: bool = True


class RunRef(BaseModel):
    run: str


class ResolveReq(RunRef):
    revenue_usd: int | None = Field(default=None, gt=0, le=10**10)


class _Edge:
    """Caps request bodies and maps /mcp onto the mounted app's /mcp/."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            if scope["path"] == "/mcp":
                scope = {**scope, "path": "/mcp/", "raw_path": b"/mcp/"}
            length = dict(scope["headers"]).get(b"content-length")
            chunked = length is None and scope["method"] in ("POST", "PUT", "PATCH")
            if chunked or (length and (not length.isdigit() or int(length) > MAX_BODY)):
                await send({"type": "http.response.start", "status": 413,
                            "headers": [(b"content-length", b"0")]})
                await send({"type": "http.response.body", "body": b""})
                return
        await self.app(scope, receive, send)


def create_app():
    sessions: OrderedDict[str, Session] = OrderedDict()
    public = build_server(Store(), streamable_http_path="/", stateless_http=True)
    mcp_app = public.streamable_http_app()

    @asynccontextmanager
    async def lifespan(_):
        async with public.session_manager.run():
            yield

    app = FastAPI(title="cyber-quote-intake-agent", version=__version__, lifespan=lifespan)

    def session(sid: str) -> Session:
        sid = sid[:64] or "shared"
        if sid not in sessions:
            sessions[sid] = Session()
            while len(sessions) > MAX_SESSIONS:
                sessions.popitem(last=False)
        sessions.move_to_end(sid)
        return sessions[sid]

    def find(s: Session, run_id: str) -> dict:
        if run_id not in s.runs:
            raise HTTPException(404, "that run is gone; run the case again")
        return s.runs[run_id]

    def state(s: Session) -> dict:
        return {
            "quotes": s.store.rows(
                "SELECT a.company, q.status, q.premium_usd, q.limit_usd, q.version"
                " FROM quotes q JOIN accounts a USING (domain) ORDER BY a.company"),
            "audit": s.store.rows(
                "SELECT seq, actor, action, detail, hash FROM audit ORDER BY seq DESC LIMIT 12"),
            "audit_intact": s.store.audit_intact()}

    @app.get("/health")
    def health():
        return {"status": "ok", "version": __version__, "model_gateway": llm.configured()}

    @app.get("/api/cases")
    def cases():
        return [{"id": k, **v} for k, v in CASES.items()]

    @app.get("/api/tools")
    async def tools():
        listed = await public.list_tools()
        return [{"name": t.name, "permission": PERMISSIONS[t.name],
                 "description": t.description} for t in listed]

    @app.post("/api/run")
    async def run(req: RunReq, request: Request, x_session: str = Header("")):
        if req.case not in CASES:
            raise HTTPException(404, "unknown case")
        s = session(x_session)
        visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        out = await agent.run_case(s.store, req.case, req.email, req.use_model, visitor)
        out["run"] = secrets.token_hex(4)
        s.runs[out["run"]] = out
        while len(s.runs) > 20:
            s.runs.popitem(last=False)
        return {**out, "state": state(s)}

    @app.post("/api/resolve")
    async def resolve(req: ResolveReq, x_session: str = Header("")):
        s = session(x_session)
        r = find(s, req.run)
        if r["outcome"] != "needs_person":
            raise HTTPException(409, "this run is not waiting for an answer")
        try:
            await agent.resolve(s.store, r, req.revenue_usd)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {**r, "state": state(s)}

    async def gated(sid: str, run_id: str, action: str, needs: str, then: str):
        s = session(sid)
        r = find(s, run_id)
        if r["outcome"] != needs:
            raise HTTPException(409, f"nothing to {action} on this run")
        step = await agent.human_write(s.store, r["change_id"], action)
        if not step["ok"]:
            raise HTTPException(409, step["error"])
        r["outcome"] = then
        r["trace"].append(step)
        return {**r, "state": state(s)}

    @app.post("/api/approve")
    async def approve(req: RunRef, x_session: str = Header("")):
        return await gated(x_session, req.run, "commit", "awaiting_approval", "committed")

    @app.post("/api/rollback")
    async def rollback(req: RunRef, x_session: str = Header("")):
        return await gated(x_session, req.run, "rollback", "committed", "rolled_back")

    @app.post("/api/agent-commit")
    async def agent_commit(req: RunRef, x_session: str = Header("")):
        s = session(x_session)
        r = find(s, req.run)
        if not r["change_id"]:
            raise HTTPException(409, "nothing is staged on this run")
        step = await agent.agent_tries_to_commit(s.store, r["change_id"])
        return {"step": step, "state": state(s)}

    @app.post("/api/tamper")
    def tamper(x_session: str = Header("")):
        s = session(x_session)
        s.store.tamper()
        return state(s)

    @app.get("/api/eval")
    async def evaluate(break_control: bool = False):
        return await evals.run(cross_check=not break_control)

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/mcp", mcp_app)
    return _Edge(app)


app = create_app()
