from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import analyze as an
from . import evaluate as ev
from . import llm
from . import profile as P
from .data import bundle

STATIC = Path(__file__).parent / "static"
MAX_BODY = 450_000

app = FastAPI(title="robot-recording-ingest-desk", docs_url=None, redoc_url=None)


class FileIn(BaseModel):
    name: str = Field(max_length=80)
    text: str


class AnalyzeIn(BaseModel):
    files: list[FileIn] | None = None
    anchors: dict[str, str] = {}
    use_model: bool = True


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return fwd.split(",")[0].strip()


def _files(body: AnalyzeIn) -> dict[str, str]:
    return {f.name: f.text for f in body.files} if body.files else bundle()


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": llm.enabled()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/bundle")
def get_bundle():
    return {"files": [{"name": n, "bytes": len(t), "preview": "\n".join(t.splitlines()[:4])[:300]} for n, t in bundle().items()],
            "model": llm.enabled()}


@app.post("/api/analyze")
def run_analyze(body: AnalyzeIn, request: Request):
    try:
        return an.analyze(_files(body), body.anchors, body.use_model, _visitor(request))
    except P.ParseError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/questions")
def questions(body: AnalyzeIn, request: Request):
    try:
        return {"questions": an.draft_questions(_files(body), _visitor(request)), "model": llm.enabled()}
    except P.ParseError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/eval")
def run_eval():
    return ev.run()
