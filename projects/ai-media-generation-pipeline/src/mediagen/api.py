"""FastAPI surface: REST for plans/jobs, an SSE stream for the canvas, metrics for the panel."""

import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Header, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

from mediagen import __version__
from mediagen.pipeline import Pipeline
from mediagen.service import Denied, Principal, Service
from mediagen.store import Store

STATIC = Path(__file__).parent / "static"


class PlanReq(BaseModel):
    scene: str = Field(max_length=1000)
    use_model: bool = True


class ShotPatch(BaseModel):
    size: str | None = None
    camera: str | None = None
    seconds: int | None = None
    description: str | None = Field(default=None, max_length=300)


class ApproveReq(BaseModel):
    shot_ids: list[str] | None = None


class ChaosReq(BaseModel):
    provider: str
    mode: str


class RevertReq(BaseModel):
    version: int


@asynccontextmanager
async def lifespan(app: FastAPI):
    store = Store(os.environ.get("MEDIAGEN_DB", ":memory:"))
    pipe = Pipeline(store, speed=float(os.environ.get("MEDIAGEN_SPEED", "1")))
    svc = Service(store, pipe)
    app.state.svc, app.state.pipe = svc, pipe
    pipe.start()
    svc.preload()
    yield
    await pipe.stop()


app = FastAPI(title="ai-media-generation-pipeline", version=__version__, lifespan=lifespan)


@app.exception_handler(Denied)
async def denied(_: Request, exc: Denied):
    return JSONResponse({"error": exc.msg}, status_code=exc.status)


def who_from(request: Request, token: str | None) -> Principal:
    return request.app.state.svc.principal(token)


def visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else "")) or "anon"


@app.get("/health")
async def health(request: Request) -> dict:
    return {"status": "ok", "version": __version__, "workers": request.app.state.pipe.n_workers}


@app.get("/api/session")
async def session(request: Request) -> dict:
    return request.app.state.svc.session()


@app.get("/api/workspace")
async def workspace(request: Request, x_workspace_token: str | None = Header(None)) -> dict:
    return request.app.state.svc.workspace(who_from(request, x_workspace_token))


@app.post("/api/plans")
async def make_plan(req: PlanReq, request: Request, x_workspace_token: str | None = Header(None)) -> dict:
    svc = request.app.state.svc
    who = who_from(request, x_workspace_token)
    return await svc.make_plan(who, req.scene, visitor(request), req.use_model)


@app.get("/api/plans")
async def plans(request: Request, x_workspace_token: str | None = Header(None)) -> list[dict]:
    return request.app.state.svc.plans(who_from(request, x_workspace_token))


@app.patch("/api/shots/{shot_id}")
async def edit_shot(
    shot_id: str, patch: ShotPatch, request: Request, x_workspace_token: str | None = Header(None)
) -> dict:
    return request.app.state.svc.edit_shot(who_from(request, x_workspace_token), shot_id, patch.model_dump())


@app.post("/api/shots/{shot_id}/undo")
async def undo_edit(shot_id: str, request: Request, x_workspace_token: str | None = Header(None)) -> dict:
    return request.app.state.svc.undo_edit(who_from(request, x_workspace_token), shot_id)


@app.post("/api/plans/{pid}/approve")
async def approve(pid: str, req: ApproveReq, request: Request, x_workspace_token: str | None = Header(None)) -> dict:
    return request.app.state.svc.approve(who_from(request, x_workspace_token), pid, req.shot_ids)


@app.post("/api/plans/{pid}/reject")
async def reject(pid: str, request: Request, x_workspace_token: str | None = Header(None)) -> dict:
    return request.app.state.svc.set_plan_status(who_from(request, x_workspace_token), pid, "rejected")


@app.post("/api/plans/{pid}/reopen")
async def reopen(pid: str, request: Request, x_workspace_token: str | None = Header(None)) -> dict:
    return request.app.state.svc.set_plan_status(who_from(request, x_workspace_token), pid, "proposed")


@app.get("/api/jobs")
async def jobs(request: Request, x_workspace_token: str | None = Header(None)) -> list[dict]:
    return request.app.state.svc.jobs(who_from(request, x_workspace_token))


@app.get("/api/jobs/{job_id}")
async def job(job_id: str, request: Request, x_workspace_token: str | None = Header(None)) -> dict:
    return request.app.state.svc.job(who_from(request, x_workspace_token), job_id)


@app.post("/api/jobs/{job_id}/cancel")
async def cancel(job_id: str, request: Request, x_workspace_token: str | None = Header(None)) -> dict:
    return request.app.state.svc.cancel(who_from(request, x_workspace_token), job_id)


@app.post("/api/jobs/{job_id}/regenerate")
async def regenerate(job_id: str, request: Request, x_workspace_token: str | None = Header(None)) -> dict:
    return request.app.state.svc.regenerate(who_from(request, x_workspace_token), job_id)


@app.post("/api/jobs/{job_id}/revert")
async def revert(job_id: str, req: RevertReq, request: Request, x_workspace_token: str | None = Header(None)) -> dict:
    return request.app.state.svc.revert(who_from(request, x_workspace_token), job_id, req.version)


@app.get("/api/outputs/{output_id}.svg")
async def output(output_id: str, request: Request, token: str = Query("")) -> Response:
    svg = request.app.state.svc.output_svg(who_from(request, token), output_id)
    return Response(svg, media_type="image/svg+xml")


@app.get("/api/audit")
async def audit(request: Request, x_workspace_token: str | None = Header(None)) -> list[dict]:
    return request.app.state.svc.audit_log(who_from(request, x_workspace_token))


@app.get("/api/metrics")
async def metrics(request: Request, x_workspace_token: str | None = Header(None)) -> dict:
    who = who_from(request, x_workspace_token)
    m = request.app.state.pipe.metrics(who.ws)
    m["workspace"] = request.app.state.svc.workspace(who)
    return m


@app.post("/api/chaos")
async def chaos(req: ChaosReq, request: Request, x_workspace_token: str | None = Header(None)) -> dict:
    return request.app.state.svc.chaos(who_from(request, x_workspace_token), req.provider, req.mode)


@app.post("/api/reset")
async def reset(request: Request, x_workspace_token: str | None = Header(None)) -> dict:
    return request.app.state.svc.reset(who_from(request, x_workspace_token))


@app.get("/api/eval")
async def eval_report() -> dict:
    from mediagen import evals

    return await evals.run_all()


@app.get("/api/stream")
async def stream(request: Request, token: str = Query("")):
    who = who_from(request, token)
    pipe: Pipeline = request.app.state.pipe
    q = pipe.subscribe(who.ws)

    async def gen():
        try:
            yield "retry: 2000\n\n"
            while True:
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=15)
                    yield f"data: {json.dumps(ev)}\n\n"
                except TimeoutError:
                    yield ": keepalive\n\n"
                if await request.is_disconnected():
                    break
        finally:
            pipe.unsubscribe(q)

    return StreamingResponse(
        gen(), media_type="text/event-stream", headers={"cache-control": "no-cache", "x-accel-buffering": "no"}
    )


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
