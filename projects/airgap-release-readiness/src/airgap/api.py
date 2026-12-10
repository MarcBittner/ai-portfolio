from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import bundle as bd
from . import checks, diagnose, engine, llm
from . import evaluate as ev
from .sites import SITES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="airgap-release-readiness", docs_url=None, redoc_url=None)


class SiteIn(BaseModel):
    distro: str = Field(pattern="^(eks|openshift|rke2|k3s)$")
    k8s_minor: int = Field(ge=20, le=40)
    idp: str = Field(pattern="^(keycloak|okta|entra-id|adfs-saml)$")
    current_release: str | None = Field(default=None, pattern=r"^\d+(\.\d+){1,2}$")


class ReviewIn(BaseModel):
    case: str = "agency-openshift"
    release: str | None = None
    site: SiteIn | None = None


class LogIn(BaseModel):
    text: str = Field(max_length=diagnose.MAX_BYTES)
    reviewed_by: str = Field(default="", max_length=80)


def _review(body: ReviewIn) -> dict:
    if body.case not in SITES:
        raise HTTPException(404, "unknown site")
    if body.release and body.release not in bd.RELEASES:
        raise HTTPException(404, "unknown release")
    return engine.review_site(body.case, body.release, body.site.model_dump() if body.site else None)


def _explain(facts: str, template: str, request: Request) -> dict:
    visitor = request.headers.get("x-forwarded-for", request.client.host if request.client else "")
    out = llm.explain(facts, template, visitor.split(",")[0].strip())
    return {"text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded}


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > 100_000:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/sites")
def sites():
    return {"sites": [{"id": k, "title": v["title"], "release": v["release"], "site": v["site"]} for k, v in SITES.items()],
            "releases": list(bd.RELEASES), "sample_log": diagnose.SAMPLE_LOG}


@app.post("/api/review")
def review(body: ReviewIn):
    return _review(body)


@app.post("/api/note")
def note(body: ReviewIn, request: Request):
    return _explain(*llm.summary_facts(_review(body)), request)


@app.get("/api/matrix/{release}")
def matrix(release: str):
    if release not in bd.RELEASES:
        raise HTTPException(404, "unknown release")
    return checks.matrix(release)


@app.post("/api/collect")
def collect(body: LogIn):
    """Step one on site: redact and show the file. Nothing leaves until a person releases it."""
    clean, counts = diagnose.redact(body.text)
    return {"redacted": clean, "removed": counts}


@app.post("/api/diagnose")
def diagnose_file(body: LogIn, request: Request):
    if not body.reviewed_by.strip():
        return JSONResponse({"error": "A person at the site must review the file and release it first."}, status_code=409)
    d = diagnose.diagnose(body.text)
    return {**d, "released_by": body.reviewed_by.strip(), "note": _explain(*llm.diagnosis_facts(d), request)}


@app.get("/api/eval")
def run_eval():
    return ev.run()
