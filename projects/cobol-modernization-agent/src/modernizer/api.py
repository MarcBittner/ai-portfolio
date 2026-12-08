from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import agent, evaluate, gate, llm, mcp
from .programs import PROGRAMS

app = FastAPI(title="cobol-modernization-agent")


class RunIn(BaseModel):
    program: str
    use_model: bool = True


class ReviewIn(BaseModel):
    program: str
    source: str = Field(max_length=4000)


def _known(program: str) -> dict:
    if program not in PROGRAMS:
        raise HTTPException(404, "unknown program")
    return PROGRAMS[program]


def _visitor(request: Request) -> str:
    return request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host or "")


@app.get("/health")
def health():
    return {"status": "ok", "gateway": llm.configured()}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/api/programs")
def programs():
    return PROGRAMS


@app.get("/api/samples")
def samples():
    return [c for c in evaluate.labelled() if c["class"] != "faithful"]


@app.post("/api/run")
def run(body: RunIn, request: Request):
    _known(body.program)
    return agent.start(body.program, body.use_model, _visitor(request))


@app.post("/api/runs/{run_id}/approve")
def approve(run_id: str):
    try:
        return agent.approve(run_id)
    except KeyError as exc:
        raise HTTPException(404, "unknown run") from exc


@app.post("/api/review")
def review(body: ReviewIn):
    return gate.review(body.source, _known(body.program))


@app.get("/api/roadmap")
def roadmap():
    return agent.roadmap()


@app.get("/api/eval")
def eval_table():
    return evaluate.evaluate()


@app.post("/mcp")
def mcp_endpoint(message: dict):
    reply = mcp.handle(message)
    return Response(status_code=202) if reply is None else JSONResponse(reply)
