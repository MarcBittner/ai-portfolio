from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import engine, issues, llm, render
from .profiles import BY_ID

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="selfhost-chart-test-matrix", docs_url=None, redoc_url=None)


class CheckIn(BaseModel):
    profile: str
    values: str = Field(default="", max_length=3000)


class TriageIn(BaseModel):
    text: str = Field(min_length=10, max_length=1200)


@app.exception_handler(render.RenderError)
def render_error(_: Request, exc: render.RenderError) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=422)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "helm": render.helm_version()}


@app.get("/api/matrix")
def matrix(chart: str = "release", fixed: bool = False) -> dict:
    return engine.matrix(chart, fixed)


@app.get("/api/pr")
def pr() -> dict:
    return engine.pr_diff()


@app.post("/api/check")
def check(body: CheckIn) -> dict:
    if body.profile not in BY_ID:
        raise HTTPException(404, "unknown cluster profile")
    return engine.check_custom(body.profile, body.values)


@app.get("/api/issues")
def list_issues() -> list[dict]:
    return [{k: i[k] for k in ("id", "title", "body")} for i in issues.ISSUES]


def candidates() -> list[dict]:
    return [{"profile": r["id"], "profile_name": r["name"], **f, "fix_yaml": engine.dump(f["fix"] or {})}
            for r in engine.matrix("release")["profiles"] for f in r["failures"]]


@app.post("/api/triage")
def triage(body: TriageIn, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return llm.triage(body.text, candidates(), visitor.split(",")[0].strip())


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
