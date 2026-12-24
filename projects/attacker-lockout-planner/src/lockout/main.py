"""Stateless by design: the browser holds the exports and the plan and sends them with each request."""
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import actions, planner, sample, sim

app = FastAPI(title="Attacker lockout planner")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
MAX_BODY = 1_500_000


class Documents(BaseModel):
    iam: str = Field(max_length=500_000)
    trail: str = Field(max_length=500_000)
    estate: str = Field(max_length=100_000)


class Check(BaseModel):
    documents: Documents
    plan: list[str] = Field(default_factory=list, max_length=sim.MAX_STEPS)


class Propose(BaseModel):
    documents: Documents
    keep: list[str] = Field(default_factory=list, max_length=20)


@app.middleware("http")
async def limits(request: Request, call_next):
    if request.method == "POST" and int(request.headers.get("content-length") or MAX_BODY + 1) > MAX_BODY:
        return JSONResponse({"detail": "That is more than this demo takes. Send a smaller export."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["cache-control"] = "private, no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    where = " ".join(str(p) for p in first["loc"][1:])
    return JSONResponse({"detail": f"Cannot use this input: {where}: {first['msg']}"}, 422)


@app.exception_handler(sim.InputError)
async def unusable(_: Request, e: sim.InputError):
    return JSONResponse({"detail": str(e)}, 422)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/sample")
def get_sample() -> dict:
    return {"documents": sample.documents(), "draft": sample.DRAFT}


@app.post("/api/check")
def check(body: Check) -> dict:
    case = sim.load(body.documents.model_dump())
    menu = [{k: a[k] for k in ("id", "label", "about", "breaks", "minutes")} for a in actions.catalogue(case).values()]
    return sim.run(case, body.plan) | {"menu": menu, "services": [s["name"] for s in case.services]}


@app.post("/api/plan")
def propose(body: Propose) -> dict:
    case = sim.load(body.documents.model_dump())
    unknown = [k for k in body.keep if k not in {s["name"] for s in case.services}]
    if unknown:
        raise HTTPException(422, f"No service in the estate is called {unknown[0][:60]}.")
    return planner.propose(case, body.keep)


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
