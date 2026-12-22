from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .design import design
from .model import Discovery
from .poc import run_poc
from .qualify import qualify
from .samples import SAMPLES
from .signoff import signoff

app = FastAPI(title="hybrid-storage-presales-desk")
STATIC = Path(__file__).parent / "static"


class SignoffRequest(BaseModel):
    discovery: Discovery
    accepted: list[str] = Field(default_factory=list, max_length=20)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples() -> dict:
    return {k: v.model_dump() for k, v in SAMPLES.items()}


@app.post("/api/qualify")
def api_qualify(d: Discovery) -> dict:
    return qualify(d)


@app.post("/api/design")
def api_design(d: Discovery) -> dict:
    try:
        return design(d)
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.post("/api/poc")
def api_poc(d: Discovery) -> dict:
    try:
        return run_poc(d)
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.post("/api/signoff")
def api_signoff(r: SignoffRequest) -> dict:
    return signoff(r.discovery, r.accepted)
