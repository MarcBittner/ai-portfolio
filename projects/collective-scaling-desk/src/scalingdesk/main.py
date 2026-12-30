from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import model
from .sample import sample

app = FastAPI(title="Collective scaling desk", docs_url=None, redoc_url=None, openapi_url=None)
STATIC = Path(__file__).parent / "static"
MAX_BODY = 40_000


class Training(BaseModel):
    params_billion: float = Field(gt=0, le=2000)
    bytes_per_value: Literal[1, 2, 4] = 2
    bucket_mb: float = Field(gt=0, le=4096)
    compute_ms: float = Field(gt=0, le=1e6)
    overlap: float = Field(ge=0, le=1)


class Serving(BaseModel):
    batch: int = Field(ge=1, le=4096)
    hidden: int = Field(ge=64, le=65536)
    layers: int = Field(ge=1, le=512)
    bytes_per_value: Literal[1, 2, 4] = 2
    token_compute_ms: float = Field(gt=0, le=1e6)


class Run(BaseModel):
    a: str = Field(max_length=12_000)
    b: str = Field(max_length=12_000)
    ranks: int = Field(ge=2, le=4096)
    link_a_gbit: float = Field(gt=0, le=10_000)
    link_b_gbit: float = Field(gt=0, le=10_000)
    kind: Literal["training", "serving"]
    training: Training
    serving: Serving


@app.middleware("http")
async def limit_and_headers(request: Request, call_next):
    size = request.headers.get("content-length", "0")
    if request.method == "POST" and (not size.isdigit() or int(size) > MAX_BODY):
        return JSONResponse({"detail": "request too large"}, status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/sample")
def get_sample():
    return sample()


@app.post("/api/compare")
def compare(run: Run):
    try:
        fa = model.fit(model.parse(run.a, "Fabric A results"), run.ranks)
        fb = model.fit(model.parse(run.b, "Fabric B results"), run.ranks)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None
    fa["checks"] = model.checks(fa, run.link_a_gbit)
    fb["checks"] = model.checks(fb, run.link_b_gbit)
    work = getattr(run, run.kind).model_dump()
    res = {"a": fa, "b": fb, "rows": model.compare(fa, fb, run.kind, work)}
    res["brief"] = model.brief(res, run.kind, run.ranks)
    return res
