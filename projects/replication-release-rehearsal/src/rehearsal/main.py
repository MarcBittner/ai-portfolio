import hashlib
import hmac
import json
import logging
import secrets
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import cluster, plan, sample
from .files import Plan
from .run import Files, rehearse
from .sqlguard import Refused

STATIC = Path(__file__).parent / "static"
log = logging.getLogger("rehearsal")
places = threading.BoundedSemaphore(1)
secret = secrets.token_bytes(32)


@asynccontextmanager
async def lifespan(_: FastAPI):
    cluster.prepare()
    yield


app = FastAPI(title="Replication release rehearsal", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


class FixBody(BaseModel):
    plan: Plan
    patches: list[plan.Patch]


class Proof(BaseModel):
    plan: Plan
    queries: list[Annotated[str, Field(max_length=20_000)]] = Field(default=[], max_length=3)
    proof: str


def seal(p: Plan, queries: list[str]) -> str:
    return hmac.new(secret, json.dumps([p.model_dump(), queries]).encode(), hashlib.sha256).hexdigest()


@app.middleware("http")
async def limits(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > 400_000:
        return JSONResponse({"detail": "The files are too large for this demo."}, 413)
    response = await call_next(request)
    if "cache-control" not in response.headers:
        response.headers["cache-control"] = "no-cache"
    response.headers["x-content-type-options"] = "nosniff"
    return response


@app.exception_handler(Refused)
async def refused(_: Request, e: Refused):
    return JSONResponse({"detail": str(e)}, 422)


@app.exception_handler(RequestValidationError)
async def invalid(_: Request, e: RequestValidationError):
    first = e.errors()[0]
    said = f"longer than {first['ctx']['max_length']:,} characters" if first["type"] == "string_too_long" else first["msg"]
    return JSONResponse({"detail": f"{'.'.join(str(x) for x in first['loc'][1:])}: {said}"}, 422)


@app.exception_handler(psycopg.Error)
async def database(_: Request, e: psycopg.Error):
    log.error("database: %s", e)
    return JSONResponse({"detail": "The databases of the demo stopped this rehearsal. Your files are kept. Try again."}, 424)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/start")
def start():
    rows = {t: len(r) for t, r in sample.rows().items()}
    return {
        "plan": sample.start(),
        "samples": [{"name": n, "release": r} for n, r in sample.SAMPLES],
        "tables": [{"name": t, "rows": rows[t]} for t in sample.TABLES],
        "reports": [{"title": t, "query": q} for t, q in sample.REPORTS.values()],
    }


@app.post("/api/rehearse")
def run(p: Plan):
    if not places.acquire(timeout=20):
        raise HTTPException(429, "Other visitors are rehearsing. Try again in a few seconds.")
    try:
        result = rehearse(p)
    finally:
        places.release()
    if not result["failed"]:
        result["runbook"] = plan.steps(p, result["queries"])
        result["proof"] = seal(p, result["queries"]) if result["ok"] else ""
    return result


@app.post("/api/fix")
def fix(body: FixBody):
    p = body.plan
    for patch in body.patches[:20]:
        p = plan.patched(p, patch)
    Files(p)
    return p


@app.post("/api/runbook")
def runbook(body: Proof):
    if not hmac.compare_digest(body.proof.encode(), seal(body.plan, body.queries).encode()):
        raise HTTPException(409, "These files were not rehearsed, or the demo restarted since. Rehearse again.")
    return Response(
        plan.bundle(body.plan, body.queries),
        media_type="application/zip",
        headers={
            "content-disposition": 'attachment; filename="replication-runbook.zip"',
            "cache-control": "private, no-store",
        },
    )


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
