import threading
import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from cra import __version__, audit, brief, gateway
from cra.app_under_test import BY_KEY, ENDPOINTS, USERS

STATIC = Path(__file__).parent / "static"
JOBS: dict[str, dict] = {}

app = FastAPI(title="case-record-access-auditor", version=__version__)


class Controls(BaseModel):
    row_guard: bool = False
    egress_check: bool = False


class AuditIn(Controls):
    use_model: bool = False


class TryIn(Controls):
    endpoint: str = Field(max_length=40)
    user: str = Field(max_length=40)
    param: int = Field(default=0, ge=0, le=100)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def _narrate(job: str, a: dict, visitor: str) -> None:
    try:
        g = gateway.chat(*brief.build_prompt(a), visitor, max_tokens=110)
    except RuntimeError as e:
        JOBS[job] = {"state": "done", "used": False, "note": f"Model not used: {e}."}
        return
    out = {"state": "done", "tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        JOBS[job] = out | {"used": False, "note": "The gateway answered without a language model; the code-written brief stands."}
        return
    ok, why = brief.verify(g["text"], a)
    JOBS[job] = out | {"used": ok, "text": g["text"], "check": why}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "endpoints": len(ENDPOINTS)}


@app.get("/api/state")
def state() -> dict:
    return {"users": [{"id": u.id, "name": u.name} for u in USERS.values()],
            "endpoints": [{"key": e.key, "route": e.route, "params": e.probes()} for e in ENDPOINTS],
            "gateway": bool(gateway.URL)}


@app.post("/api/audit")
def run_audit(body: AuditIn, request: Request) -> dict:
    a = audit.audit(body.row_guard, body.egress_check)
    out = a | {"brief": brief.code_brief(a)}
    if body.use_model and a["findings"]:
        job = uuid.uuid4().hex[:12]
        JOBS[job] = {"state": "pending"}
        while len(JOBS) > 50:
            JOBS.pop(next(iter(JOBS)))
        threading.Thread(target=_narrate, args=(job, a, _visitor(request)), daemon=True).start()
        out["job"] = job
    return out


@app.post("/api/try")
def try_request(body: TryIn) -> dict:
    if body.endpoint not in BY_KEY or body.user not in USERS:
        raise HTTPException(404, "unknown endpoint or user")
    probes = BY_KEY[body.endpoint].probes()
    if body.param >= len(probes):
        raise HTTPException(422, "no such parameter choice")
    return audit.call(body.endpoint, body.user, probes[body.param], body.row_guard, body.egress_check)


@app.get("/api/job/{job}")
def job(job: str) -> dict:
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]


@lru_cache(maxsize=1)
def _eval() -> dict:
    return audit.evaluate()


@app.get("/api/eval")
def eval_report() -> dict:
    return _eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
