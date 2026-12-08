"""FastAPI app: scoped voice-session tokens, agent runs with approval and resume, evals.

  GET  /health                     liveness
  GET  /scenarios                  guided scenarios
  POST /voice/session              mint a scoped session token (room grant + tool scopes)
  POST /runs                       start a run with a token
  GET  /runs/{id}                  run state, steps and the user's workspace
  GET  /runs/{id}/stream           the same, as server-sent events until it settles
  POST /runs/{id}/decide           approve or decline the held action
  POST /runs/{id}/resume           resume a crashed run
  GET  /eval?variant=              regression suite and gate
"""

import asyncio
import json
import os
import re
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from tool_agent import __version__, evals, session
from tool_agent.agent import Conflict, Runtime
from tool_agent.policy import VARIANTS
from tool_agent.scenarios import SCENARIOS
from tool_agent.store import USERS, Store

_STATIC = Path(__file__).parent / "static"
_WS = re.compile(r"^[a-z0-9]{8,32}$")
_SETTLED = ("awaiting_approval", "done", "error", "crashed")


class SessionReq(BaseModel):
    ws: str
    user: str = "alice"
    template: str = "assistant"


class RunReq(BaseModel):
    token: str = Field(max_length=2000)
    task: str = Field(min_length=1, max_length=600)
    mode: str = Field(default="auto", pattern="^(auto|rules)$")
    crash_after: int | None = Field(default=None, ge=1, le=3)
    scenario: str = Field(default="", max_length=20)


class DecideReq(BaseModel):
    approve: bool


def create_app() -> FastAPI:
    app = FastAPI(title="voice-assistant-tool-agent", version=__version__)
    rt = Runtime(Store())

    def _claims(token: str) -> dict:
        try:
            return session.verify(token)
        except ValueError as exc:
            raise HTTPException(401, str(exc)) from exc

    def _run_or_404(run_id: str) -> dict:
        view = rt.view(run_id)
        if view is None:
            raise HTTPException(404, "no such run")
        return view

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "version": __version__,
                "gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}

    @app.get("/scenarios")
    def scenarios() -> dict:
        return {"scenarios": SCENARIOS, "templates": session.TEMPLATES}

    @app.post("/voice/session")
    def voice_session(req: SessionReq) -> dict:
        if not _WS.match(req.ws) or req.user not in USERS or req.template not in session.TEMPLATES:
            raise HTTPException(422, "invalid workspace, user or template")
        token = session.mint(req.user, req.ws, req.template)
        claims = session.verify(token)
        return {"token": token, "user": req.user, "scopes": claims["scopes"],
                "room": claims["video"], "expires_in": session.TTL}

    @app.post("/runs", status_code=202)
    def start_run(req: RunReq) -> dict:
        claims = _claims(req.token)
        run = rt.create(claims["ws"], claims["sub"], req.task, claims["scopes"],
                        scenario=req.scenario, mode=req.mode, crash_after=req.crash_after)
        rt.start(run["id"])
        return {"id": run["id"]}

    @app.get("/runs/{run_id}")
    def get_run(run_id: str) -> dict:
        return _run_or_404(run_id)

    @app.get("/runs/{run_id}/stream")
    async def stream(run_id: str) -> StreamingResponse:
        _run_or_404(run_id)

        async def events():
            last = ""
            for _ in range(1200):
                view = rt.view(run_id)
                body = json.dumps(view)
                if body != last:
                    last = body
                    yield f"data: {body}\n\n"
                if view["status"] in _SETTLED:
                    return
                await asyncio.sleep(0.25)

        return StreamingResponse(events(), media_type="text/event-stream",
                                 headers={"cache-control": "no-cache"})

    @app.post("/runs/{run_id}/decide")
    def decide(run_id: str, req: DecideReq) -> dict:
        _run_or_404(run_id)
        try:
            rt.decide(run_id, req.approve)
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc
        rt.start(run_id)
        return {"id": run_id, "decision": "approved" if req.approve else "declined"}

    @app.post("/runs/{run_id}/resume")
    def resume(run_id: str) -> dict:
        _run_or_404(run_id)
        try:
            rt.resume(run_id)
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc
        rt.start(run_id)
        return {"id": run_id, "resumed": True}

    @app.get("/eval")
    def eval_suite(variant: str = "current") -> dict:
        if variant not in VARIANTS:
            raise HTTPException(422, f"variant must be one of {sorted(VARIANTS)}")
        return evals.run_suite(variant)

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(_STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=_STATIC), name="static")
    return app


app = create_app()
