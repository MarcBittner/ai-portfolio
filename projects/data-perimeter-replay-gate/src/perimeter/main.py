from __future__ import annotations

import asyncio
import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import release, sample
from .org import Org, parse_org
from .policy import load_json
from .repairs import Candidate, apply_safe, candidates, case_candidates
from .replay import Acceptance, CaseResult, Group, Result, Scenario, run
from .trail import records_from

MAX_BODY = 6_000_000
LARGE_BODY = 400_000
WAIT_SECONDS = 30.0

_large = asyncio.Lock()
app = FastAPI(title="Data perimeter replay gate")

class Ask(BaseModel):
    policy: str = Field(max_length=60_000)
    policy_name: str = Field("data-perimeter", min_length=1, max_length=128)
    target: str = Field("ou-production", max_length=80)
    days: int = Field(45, ge=1, le=400)
    accepted: list[Acceptance] = Field(default=[], max_length=100)
    org: str | None = None
    log: str | None = None

class RepairAsk(Ask):
    kind: Literal["caller", "case"]
    id: str

class FileAsk(BaseModel):
    text: str

@app.middleware("http")
async def limit_body(request: Request, call_next: Any) -> Response:
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if not size.isdigit():
            return JSONResponse({"detail": "Send a Content-Length header."}, 411)
        if int(size) > MAX_BODY:
            return JSONResponse({"detail": "That is over 6 MB. Export fewer days or fewer accounts."}, 413)
        if int(size) > LARGE_BODY:
            # One large log at a time, and the next is not even read until then, keeps memory flat.
            try:
                await asyncio.wait_for(_large.acquire(), WAIT_SECONDS)
            except TimeoutError:
                return JSONResponse({"detail": "Other large logs are being replayed. Try again in a minute."}, 429)
            try:
                return await call_next(request)
            finally:
                _large.release()
    return await call_next(request)

@app.exception_handler(ValueError)
async def bad_input(_: Request, e: ValueError) -> JSONResponse:
    broken = isinstance(e, UnicodeError)
    return JSONResponse({"detail": "The input holds a broken character." if broken else str(e)}, 422)

@app.exception_handler(RequestValidationError)
async def bad_request(_: Request, e: RequestValidationError) -> JSONResponse:
    first = e.errors()[0]
    where = ".".join(str(p) for p in first["loc"] if p != "body")
    return JSONResponse({"detail": f"{where}: {first['msg']}"}, 422)

@lru_cache(maxsize=1)
def _sample() -> Scenario:
    return Scenario.load(sample.policy_text(), sample.org_text(), sample.records(), "ou-production", 45)

def scenario(ask: Ask) -> Scenario:
    own = {"policy_name": ask.policy_name, "accepted": ask.accepted}
    if ask.org is None and ask.log is None:
        base = _sample()
        return Scenario(ask.policy, base.org, base.calls, ask.target, ask.days, log_hash=base.log_hash, **own)
    log = sample.records() if ask.log is None else records_from(load_json(ask.log, "The log"))
    return Scenario.load(ask.policy, ask.org or sample.org_text(), log, ask.target, ask.days, **own)

def _group(g: Group) -> dict[str, Any]:
    w = g.workload
    return {
        "id": g.id, "status": g.status, "caller": g.caller, "name": g.name, "listed": w is not None,
        "owner": w.owner if w else None, "data": w.data if w else None, "on_failure": g.on_failure,
        "impact": w.note if w else None, "calls": g.calls, "actions": g.actions, "networks": g.networks,
        "last": g.last, "gap_hours": g.gap_hours, "why": g.why, "node": g.node, "policy": g.policy, "sid": g.sid,
        "trace": g.trace, "example": g.example, "note": g.note,
    }  # fmt: skip

def _case(c: CaseResult, bad: bool) -> dict[str, Any]:
    return {"name": c.name, "why": c.why, "bad": bad, "unknown": c.verdict == "UNKNOWN", "stopped_by": c.stopped_by}

def _result(r: Result) -> dict[str, Any]:
    return {
        "go": r.go, "holds": r.holds, "groups": [_group(g) for g in r.groups],
        "theft": [_case(c, c.open) for c in r.theft], "must_work": [_case(c, c.refused) for c in r.must_work],
        "gaps": r.gaps, "counts": r.counts, "size": r.size, "window": r.window, "disagree": r.disagree,
    }  # fmt: skip

def _targets(org: Org) -> list[dict[str, str]]:
    return [{"id": n.id, "name": " / ".join(p.name for p in org.path(n.id)), "kind": n.kind} for n in org.nodes]

def _candidate(c: Candidate) -> dict[str, Any]:
    return {
        "kind": c.kind, "label": c.label, "detail": c.detail, "policy": c.policy, "safe": c.safe, "wide": c.wide,
        "opens": c.opens, "breaks": c.breaks, "fixes": c.also_fixes,
    }  # fmt: skip

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

@app.get("/api/sample")
def get_sample() -> dict[str, Any]:
    return {
        "policy": sample.policy_text(),
        "policy_name": "data-perimeter",
        "org": sample.org_text(),
        "targets": _targets(_sample().org),
        "records": len(_sample().calls),
    }

@app.get("/api/sample/log")
def get_sample_log() -> Response:
    body = '{"Records": ' + sample.records_text() + "}"
    return Response(body, media_type="application/json", headers=_download("sample-cloudtrail.json"))

@app.post("/api/replay")
def replay(ask: Ask) -> dict[str, Any]:
    return _result(run(scenario(ask)))

@app.post("/api/repairs")
def repairs(ask: RepairAsk) -> list[dict[str, Any]]:
    s = scenario(ask)
    before = run(s)
    if ask.kind == "caller":
        group = next((g for g in before.groups if g.id == ask.id), None)
        found = candidates(s, group, before) if group and group.status == "refused" else None
    else:
        case = next((c for c in before.must_work if c.name == ask.id), None)
        found = case_candidates(s, case, before) if case and case.refused else None
    if found is None:
        raise HTTPException(409, "This is no longer refused under the policy you sent.")
    return [_candidate(c) for c in found]

@app.post("/api/apply-safe")
def safe(ask: Ask) -> dict[str, Any]:
    s = scenario(ask)
    policy, steps, finished = apply_safe(s)
    return {"policy": policy, "steps": steps, "finished": finished, "result": _result(run(s.with_policy(policy)))}

@app.post("/api/organization")
def organization(ask: FileAsk) -> dict[str, Any]:
    return {"targets": _targets(parse_org(ask.text))}

@app.post("/api/policy")
def policy(ask: FileAsk) -> dict[str, Any]:
    return release.policy_from(ask.text)

@app.post("/api/record")
def change_record(ask: Ask) -> Response:
    s = scenario(ask)
    return PlainTextResponse(release.record(s, run(s)), headers=_download("change-record.md"))

@app.post("/api/terraform")
def terraform(ask: Ask) -> Response:
    s = scenario(ask)
    r = run(s)
    if not r.go:
        raise HTTPException(409, "On hold, so there is no Terraform to release. " + " ".join(r.holds))
    return PlainTextResponse(release.terraform(s), headers=_download("perimeter.tf"))

def _download(name: str) -> dict[str, str]:
    return {"Content-Disposition": f'attachment; filename="{name}"'}

_dist = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
if _dist.is_dir():
    app.mount("/", StaticFiles(directory=_dist, html=True))
