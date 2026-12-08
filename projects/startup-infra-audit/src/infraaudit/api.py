from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel

from . import llm
from .audit import AuditError, Session, Store, validate
from .data import CLEAN, SAMPLE
from .rules import RULES

STATIC = Path(__file__).parent / "static"
MAX_BODY = 300_000
MAX_WORDING = 30
SAMPLES = {"startup": SAMPLE, "clean": CLEAN}

app = FastAPI(title="startup-infra-audit", docs_url=None, redoc_url=None)
store = Store()


class ScanIn(BaseModel):
    session: str
    sample: str = "startup"
    files: dict[str, str] | None = None


class FindingIn(BaseModel):
    session: str
    id: str


class SessionIn(BaseModel):
    session: str


@app.exception_handler(AuditError)
async def _audit_error(_: Request, exc: AuditError):
    return JSONResponse({"error": exc.message}, status_code=exc.status)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/rules")
def rules():
    return {"rules": [r.__dict__ for r in RULES.values()]}


@app.post("/api/scan")
def scan(body: ScanIn):
    if body.files is not None:
        files, source = validate(body.files), "your files"
    elif body.sample in SAMPLES:
        files, source = dict(SAMPLES[body.sample]), f"sample: {body.sample}"
    else:
        raise HTTPException(404, "unknown sample")
    store.put(body.session, Session(files, source))
    return store.get(body.session).snapshot()


@app.get("/api/state")
def state(session: str):
    return store.get(session).snapshot()


@app.get("/api/file")
def file(session: str, path: str):
    s = store.get(session)
    if path not in s.files:
        raise HTTPException(404, "unknown file")
    return {"path": path, "text": s.files[path], "original": s.original.get(path, "")}


@app.post("/api/fix")
def fix(body: FindingIn):
    s = store.get(body.session)
    entry = s.apply(body.id)
    return {"applied": entry, **s.snapshot()}


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    return fwd.split(",")[0].strip()


def _count(s: Session) -> None:
    if s.explains >= MAX_WORDING:
        raise HTTPException(429, "model wording limit reached for this session")
    s.explains += 1


@app.post("/api/explain")
def explain(body: FindingIn, request: Request):
    s = store.get(body.session)
    f = s.finding_json(s.get(body.id))
    _count(s)
    out = llm.explain(f, _visitor(request))
    return {"id": f["id"], "text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded}


@app.post("/api/brief")
def brief(body: SessionIn, request: Request):
    s = store.get(body.session)
    top = s.plan()[:3]
    if not top:
        return {"text": "Nothing left to fix in these files.", "tier": "offline", "label": "no findings", "grounded": True}
    _count(s)
    out = llm.brief(top, _visitor(request))
    return {"text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded}


@app.get("/api/patch", response_class=PlainTextResponse)
def patch(session: str):
    return store.get(session).diff() or "# no changes yet\n"
