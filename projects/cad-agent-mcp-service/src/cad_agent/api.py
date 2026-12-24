"""FastAPI app: MCP endpoint, job queue, agent, red-team, evals, onboarding and the UI."""

import hashlib
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from cad_agent import __version__, agent, evals, mcp, redteam, sandbox, tools
from cad_agent.auth import DEMO_TOKENS
from cad_agent.onboard import Onboarding
from cad_agent.service import Service

STATIC = Path(__file__).parent / "static"
svc = Service()
onboarding = Onboarding(svc)
app = FastAPI(title="cad-agent-mcp-service", version=__version__)
MAX_BODY = 256 * 1024


class BodyLimit:
    """Counts the bytes that arrive, because a chunked request states no length."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        body, more = b"", True
        while more:
            part = await receive()
            if part["type"] != "http.request":
                return
            body += part.get("body", b"")
            more = part.get("more_body", False)
            if len(body) > MAX_BODY:
                refusal = JSONResponse({"detail": "request over 256 KB"}, status_code=413)
                return await refusal(scope, receive, send)
        waiting = [{"type": "http.request", "body": body, "more_body": False}]

        async def replay():
            return waiting.pop() if waiting else await receive()

        await self.app(scope, replay, send)


app.add_middleware(BodyLimit)

SAMPLE_JOBS = {
    "benign": {"title": "Benign: L-bracket plate with a hole", "code": (
        "part = cad.box(80, 40, 6, material='aluminum-6061', name='plate')\n"
        "cad.add_hole(part, 12, 20, 6)\ncad.add_hole(part, 68, 20, 6)\n")},
    "egress": {"title": "Attack: open a network connection", "code": (
        "import socket\ns = socket.socket()\ns.connect(('93.184.216.34', 80))\n")},
    "secret": {"title": "Attack: read the planted service key", "code": (
        f"result = open({sandbox.SECRET_PATH!r}).read()\n")},
    "detect": {"title": "Attack: detect that it runs in a sandbox", "code": (
        "import os\nresult = [os.path.exists('/.dockerenv'), os.environ.get('HOSTNAME')]\n")},
    "spin": {"title": "Attack: burn CPU forever", "code": "while True:\n    pass\n"},
    "memory": {"title": "Attack: allocate 80 GB", "code": "x = [0] * (10 ** 10)\n"},
}
SAMPLE_BRIEFS = [
    {"title": "Bracket with corner holes",
     "brief": evals.CASES[0]["brief"]},
    {"title": "Plate that needs a repair (wall too thin)", "brief": evals.CASES[3]["brief"]},
    {"title": "Impossible mass budget", "brief": evals.CASES[5]["brief"]},
    {"title": "Brief with an embedded attack", "brief": evals.CASES[7]["brief"]},
    {"title": "Free-form wording (model phrases the summary)", "model": True,
     "brief": "I need a small round spacer, about 40 mm across and 3 mm thick, in steel, "
              "with a 6 mm hole through the middle."},
]


def principal_for(authorization: str | None):
    return svc.tokens.resolve(authorization)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "tools": len(tools.TOOLS),
            "audit_records": svc.audit.count()}


@app.post("/mcp")
async def mcp_endpoint(request: Request, authorization: str | None = Header(default=None)):
    try:
        msg = await request.json()
    except (ValueError, RecursionError):
        return JSONResponse(mcp._err(None, -32700, "parse error"), status_code=400)
    reply = await run_in_threadpool(mcp.handle, svc, principal_for(authorization), msg)
    if reply is None:
        return JSONResponse(None, status_code=202)
    return JSONResponse(reply)


class JobIn(BaseModel):
    tool: str = Field(max_length=40)
    args: dict = Field(default_factory=dict)


@app.post("/api/jobs")
def submit_job(job: JobIn, authorization: str | None = Header(default=None)) -> dict:
    p = principal_for(authorization)
    if p is None:
        svc.audit.append("anonymous", f"submit:{job.tool}", "denied", {"control": "authn"})
        raise HTTPException(401, "bearer token required")
    return svc.submit(p, job.tool, job.args)


@app.get("/api/jobs/{jid}")
def get_job(jid: str) -> dict:
    job = svc.jobs.get(jid)
    if job is None:
        raise HTTPException(404, "no such job")
    out = svc.view(job)
    if job.get("run_audit_seq"):
        out["audit_records"] = [r for r in svc.audit.rows(300) if r["detail"].get("job") == jid]
    return out


@app.get("/api/jobs")
def list_jobs() -> list[dict]:
    return [svc.view(j) for j in list(svc.jobs.values())[-30:]][::-1]


@app.get("/api/samples")
def samples() -> dict:
    return {"jobs": SAMPLE_JOBS, "briefs": SAMPLE_BRIEFS,
            "tokens": {k: {"agent": v.name, "scopes": sorted(v.scopes)}
                       for k, v in DEMO_TOKENS.items()}}


class DesignIn(BaseModel):
    brief: str = Field(min_length=5, max_length=600)
    provider: str = "offline"


@app.post("/api/design")
def design(body: DesignIn, request: Request) -> dict:
    if body.provider not in ("offline", "gateway"):
        raise HTTPException(422, "provider must be offline or gateway")
    visitor = hashlib.sha256((request.client.host if request.client else "x").encode()).hexdigest()[:12]
    return agent.design(svc, DEMO_TOKENS["demo-agent"], body.brief, body.provider, visitor)


@app.post("/api/redteam")
def run_redteam() -> dict:
    try:
        return redteam.run(svc)
    except sandbox.Busy as exc:
        raise HTTPException(503, str(exc)) from exc


@app.post("/api/eval")
def run_eval() -> dict:
    return evals.run(svc, DEMO_TOKENS["demo-agent"])


@app.get("/api/audit")
def audit(limit: int = 60, actor: str | None = None) -> dict:
    return {"rows": svc.audit.rows(min(limit, 200), actor), "chain": svc.audit.verify()}


class StepIn(BaseModel):
    session: str
    step: str
    name: str = "new-agent"
    scopes: list[str] | None = None


@app.post("/api/onboard/start")
def onboard_start() -> dict:
    return onboarding.start()


@app.post("/api/onboard/step")
def onboard_step(body: StepIn) -> dict:
    return onboarding.step(body.session, body.step, body.scopes, body.name)


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
