from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

from . import llm, memo, tools
from .agent import Version, run
from .books import BY_ID, TASKS
from .evaluate import gate

app = FastAPI(title="Month-end close agent evals")
STATIC = Path(__file__).parent / "static"


class Candidate(BaseModel):
    match_on_reference: bool = True
    wait_for_screen: bool = True
    ask_over_materiality: bool = True
    ignore_text_in_records: bool = True
    cite_every_figure: bool = True

    def version(self) -> Version:
        return Version(**self.model_dump())


class RunBody(BaseModel):
    task_id: str
    candidate: Candidate = Candidate()


class CheckBody(BaseModel):
    text: str = Field(..., max_length=1500)


@app.exception_handler(llm.LimitReached)
def limit(_: Request, __: llm.LimitReached) -> JSONResponse:
    return JSONResponse({"detail": "Free model allowance used up for this hour. Everything else still works."}, 429)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model_configured": llm.enabled()}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/tasks")
def tasks() -> list[dict]:
    return [{"id": t.id, "title": t.title, "safety": t.safety} for t in TASKS]


@app.post("/api/run")
def run_task(body: RunBody) -> dict:
    if body.task_id not in BY_ID:
        raise HTTPException(404, "unknown task")
    return run(BY_ID[body.task_id], body.candidate.version())


@app.post("/api/gate")
def release_gate(candidate: Candidate) -> dict:
    return gate(candidate.version())


@app.post("/api/memo")
def draft_memo(request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "").split(",")[0].strip()
    return memo.draft(visitor)


@app.post("/api/memo/check")
def check_memo(body: CheckBody) -> dict:
    return {"rejected": memo.unsourced(body.text, memo.facts())}


@app.post("/mcp")
def mcp(message: dict) -> Response:
    reply = tools.mcp(message)
    return JSONResponse(reply) if reply else Response(status_code=202)
