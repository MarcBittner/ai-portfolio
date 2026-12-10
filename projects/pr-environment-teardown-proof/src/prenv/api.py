from __future__ import annotations

import threading
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import gates, llm
from .cloud import Cloud, CloudError
from .samples import SAMPLES
from .spec import Spec, SpecError, estimate, fixed

STATIC = Path(__file__).parent / "static"
MAX_SESSIONS = 200
MAX_MODEL_CALLS = 30

app = FastAPI(title="pr-environment-teardown-proof", docs_url=None, redoc_url=None)
_clouds: OrderedDict[str, Cloud] = OrderedDict()
_lock = threading.Lock()


def cloud_for(session: str) -> Cloud:
    with _lock:
        cloud = _clouds.pop(session, None) or Cloud()
        _clouds[session] = cloud
        while len(_clouds) > MAX_SESSIONS:
            _clouds.popitem(last=False)
        return cloud


class SpecIn(BaseModel):
    spec: dict


class Act(BaseModel):
    session: str = Field(max_length=64)
    spec: dict = Field(default_factory=dict)
    name: str = Field("", max_length=21)
    leftovers: bool = False


class Words(BaseModel):
    session: str = Field(max_length=64)
    text: str = Field(min_length=3, max_length=500)


@app.exception_handler(SpecError)
@app.exception_handler(CloudError)
async def _refused(_: Request, exc: ValueError):
    return JSONResponse({"error": str(exc)}, status_code=400)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples():
    return SAMPLES


def review(spec: Spec) -> dict:
    results = gates.run(spec)
    return {"spec": spec.to_dict(), "yaml": spec.yaml(), "gates": results,
            "mergeable": all(g["passed"] for g in results), "cost": estimate(spec)}


@app.post("/api/review")
def api_review(body: SpecIn):
    return review(Spec.from_dict(body.spec))


@app.post("/api/fix")
def api_fix(body: SpecIn):
    return review(fixed(Spec.from_dict(body.spec)))


def _spend(session: str) -> None:
    cloud = cloud_for(session)
    if cloud.model_calls >= MAX_MODEL_CALLS:
        raise HTTPException(429, "model limit reached for this session")
    cloud.model_calls += 1


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return fwd.split(",")[0].strip()


@app.post("/api/read")
def api_read(body: Words, request: Request):
    _spend(body.session)
    return llm.read_request(body.text, _visitor(request))


@app.post("/api/comment")
def api_comment(body: Act, request: Request):
    _spend(body.session)
    return llm.comment(gates.run(Spec.from_dict(body.spec)), _visitor(request))


@app.get("/api/cloud")
def api_cloud(session: str):
    return cloud_for(session[:64]).view()


@app.post("/api/merge")
def api_merge(body: Act):
    cloud = cloud_for(body.session)
    return cloud.merge(Spec.from_dict(body.spec))


@app.post("/api/destroy")
def api_destroy(body: Act):
    return cloud_for(body.session).destroy(body.name, body.leftovers)


@app.post("/api/clean")
def api_clean(body: Act):
    return cloud_for(body.session).clean(body.name)
