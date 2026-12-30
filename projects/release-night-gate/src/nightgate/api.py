from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from .gate import MAX, BadInput, check
from .runbook import runbook
from .samples import SAMPLES

app = FastAPI(title="Release night gate")
PAGE = Path(__file__).parent / "static" / "index.html"


class Release(BaseModel):
    date: str = Field(max_length=10)
    waivers: str = Field("", max_length=4000)
    junit: str = Field("", max_length=MAX + 1)
    scan: str = Field("", max_length=MAX + 1)
    plan: str = Field("", max_length=MAX + 1)
    k8s: str = Field("", max_length=MAX + 1)
    job: str = Field("", max_length=MAX + 1)


@app.exception_handler(BadInput)
def bad_input(_: Request, e: BadInput):
    return JSONResponse({"field": e.field, "error": str(e)}, status_code=422)


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/samples")
def samples():
    return SAMPLES


@app.post("/api/check")
def run_check(release: Release):
    data = release.model_dump()
    result = check(data)
    return {**result, "runbook": runbook(data, result)}
