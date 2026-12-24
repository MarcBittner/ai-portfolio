"""FastAPI service and the one-page UI. Nothing a visitor changes is stored on the server."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from signoff import __version__, engine, llm, writer
from signoff.data import SAMPLE_NEEDS, SITES

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Storage release signoff", version=__version__)
Release = Literal["quotation", "construction"]


class Design(BaseModel):
    site: str
    changes: dict[str, dict[str, int]] = Field(default_factory=dict)


class Ask(Design):
    release: Release
    use_model: bool = False


class Sign(Design):
    release: Release
    approve: bool
    signer: str = Field(min_length=1, max_length=60)


class Need(BaseModel):
    need: str = Field(min_length=5, max_length=300)
    use_model: bool = False


class Memo(Design):
    release: Release
    text: str = Field(max_length=2000)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


def _assess(d: Design) -> dict:
    if d.site not in engine.BY_ID:
        raise HTTPException(404, f"unknown site {d.site!r}")
    return engine.assess(d.site, d.changes)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "sites": len(SITES), "gateway": llm.configured()}


@app.get("/api/sites")
def sites() -> dict:
    return {"sites": [{k: s[k] for k in ("id", "title", "blurb")} for s in SITES], "needs": SAMPLE_NEEDS}


@app.post("/api/assess")
def assess(d: Design) -> dict:
    return _assess(d)


@app.post("/api/memo")
def memo(a: Ask, request: Request) -> dict:
    return writer.memo(_assess(a), a.release, a.use_model, _visitor(request))


@app.post("/api/memo/check")
def memo_check(m: Memo) -> dict:
    try:
        writer.check_memo(m.text, _assess(m), m.release)
    except writer.Rejected as exc:
        return {"accepted": False, "reason": str(exc)}
    return {"accepted": True, "reason": ""}


@app.post("/api/requirement")
def requirement(n: Need, request: Request) -> dict:
    return writer.requirement(n.need, n.use_model, _visitor(request))


@app.post("/api/sign")
def sign(s: Sign) -> dict:
    result = _assess(s)
    verdict = result["releases"][s.release]
    if s.approve and not verdict["yes"]:
        raise HTTPException(409, f"Release for {s.release} cannot be signed: {len(verdict['reasons'])} items are open.")
    evidence = json.dumps(result, sort_keys=True).encode()
    return {"site": result["site"]["title"], "release": s.release, "decision": "released" if s.approve else "held",
            "signer": s.signer, "open_items": [r["ref"] for r in verdict["reasons"]],
            "evidence_hash": hashlib.sha256(evidence).hexdigest()[:16]}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
