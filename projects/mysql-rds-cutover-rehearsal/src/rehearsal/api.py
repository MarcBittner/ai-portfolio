from __future__ import annotations

import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import evaluate as ev
from . import llm, runbook
from .engine import rehearse
from .faults import FAULTS, UNKNOWN, read_keywords
from .servers import Servers, available

STATIC = Path(__file__).parent / "static"
KEEP = 50

SERVERS: Servers | None = None
BUSY = threading.Lock()
RUNS: dict[int, dict] = {}


@asynccontextmanager
async def lifespan(_: FastAPI):
    global SERVERS
    if available():
        SERVERS = Servers()
        SERVERS.start()
    yield
    if SERVERS:
        SERVERS.stop()
        SERVERS = None


app = FastAPI(title="mysql-rds-cutover-rehearsal", docs_url=None, redoc_url=None, lifespan=lifespan)


class WorryIn(BaseModel):
    worry: str = Field(min_length=3, max_length=300)


class RunIn(BaseModel):
    fault: str = "none"


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > 5000:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return fwd.split(",")[0].strip()


def _run(ident: int) -> dict:
    if ident not in RUNS:
        raise HTTPException(404, "unknown run; rehearse again")
    return RUNS[ident]


@app.get("/health")
def health():
    alive = SERVERS is not None and all(p.poll() is None for p in SERVERS.procs)
    if not alive:
        return JSONResponse({"status": "database servers down"}, status_code=503)
    return {"status": "ok", "llm_gateway": llm.enabled()}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/faults")
def faults():
    return FAULTS


@app.post("/api/pick")
def pick(body: WorryIn, request: Request):
    out = llm.pick_fault(body.worry, _visitor(request))
    out["description"] = FAULTS.get(out["fault"], "Outside what this rehearsal can inject; nothing was run.")
    out["runnable"] = out["fault"] != UNKNOWN
    return out


@app.post("/api/rehearse")
def run_rehearsal(body: RunIn):
    if body.fault not in FAULTS:
        raise HTTPException(422, "unknown fault")
    if SERVERS is None:
        raise HTTPException(503, "database servers are not available")
    if not BUSY.acquire(timeout=60):
        raise HTTPException(429, "another rehearsal is running; try again")
    try:
        result = rehearse(SERVERS, body.fault)
    finally:
        BUSY.release()
    result["id"] = max(RUNS, default=0) + 1
    RUNS[result["id"]] = result
    for old in sorted(RUNS)[:-KEEP]:
        del RUNS[old]
    return result


@app.get("/api/runs/{ident}/diagnosis")
def diagnosis(ident: int, request: Request):
    return llm.diagnose(_run(ident), _visitor(request))


@app.get("/api/runs/{ident}/notice")
def client_notice(ident: int, request: Request):
    return llm.notice(_run(ident), _visitor(request))


@app.get("/api/runs/{ident}/runbook")
def get_runbook(ident: int):
    return runbook.build(_run(ident))


@app.get("/api/eval")
def run_eval(request: Request, model: bool = False):
    if not model:
        return ev.run()
    visitor = _visitor(request)
    used: dict[str, int] = {}

    silent = 0

    def reader(text: str) -> str:
        nonlocal silent
        # Stop asking a gateway that is not answering, so the page does not hang for sixteen timeouts.
        out = llm.pick_fault(text, visitor) if silent < 2 else {"fault": read_keywords(text), "by": "keywords", "tier": "offline"}
        silent = silent + 1 if out["tier"] == "offline" else 0
        used[out["by"]] = used.get(out["by"], 0) + 1
        return out["fault"]

    report = ev.run(reader)
    report["answered_by"] = used
    return report
