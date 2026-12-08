from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import actions as ac
from . import change as ch
from . import evaluate as ev
from . import fabric as fb
from . import llm
from . import plan as pl
from . import triage as tg

STATIC = Path(__file__).parent / "static"
MAX_BODY = 20_000

app = FastAPI(title="network-change-and-maintenance-planner", docs_url=None, redoc_url=None)


class ChangeIn(BaseModel):
    id: str | None = Field(default=None, max_length=20)
    kind: str = Field(max_length=30)
    targets: list[str] = Field(max_length=4)
    start: str = Field(max_length=5)
    title: str | None = Field(default=None, max_length=120)


class Decide(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    by: str = Field(default="on-call", max_length=40)


@app.exception_handler(ch.ChangeError)
async def _change_error(_: Request, exc: ch.ChangeError):
    return JSONResponse({"error": str(exc)}, status_code=422)


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


def _visitor(request: Request) -> str:
    return (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()


def _case(cid: str) -> dict:
    if cid not in tg.CASES:
        raise HTTPException(404, "unknown case")
    return tg.CASES[cid]


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/fabric")
def fabric():
    base = fb.baseline_util()
    return {"devices": [{"name": n, **d, "ports_free": fb.spine_ports_free(n) if d["role"] == "spine" else None} for n, d in fb.DEVICES.items()],
            "tenants": [{"id": t, **v, "leaves": fb.tenant_leaves(t)} for t, v in fb.TENANTS.items()],
            "baseline_util": base, "link_gbps": fb.LINK_GBPS, "headroom_ok": fb.HEADROOM_OK}


@app.get("/api/changes")
def changes():
    return {"kinds": ch.KINDS, "seeded": [{k: v for k, v in c.items() if k != "expect"} for c in ch.SEEDED],
            "guided": ["CR-102", "CR-103", "CR-104"]}


@app.post("/api/assess")
def assess(body: ChangeIn):
    return ch.assess(body.model_dump())


@app.post("/api/brief")
def brief(body: ChangeIn, request: Request):
    a = ch.assess(body.model_dump())
    out = llm.narrate(ch.facts(a), ch.template(a), _visitor(request))
    return {"text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded, "facts": ch.facts(a)}


@app.post("/api/plan")
def plan(body: ChangeIn):
    return pl.build(body.model_dump())


@app.get("/api/cases")
def cases():
    return {"cases": [{"id": c["id"], "alert": c["alert"], "link": c["link"], "guided": c["guided"]} for c in tg.CASES.values()]}


@app.get("/api/case/{cid}")
def case(cid: str):
    c = _case(cid)
    return {"case": {k: v for k, v in c.items() if k != "label"}, "investigation": tg.investigate(c)}


@app.get("/api/case/{cid}/ref")
def case_ref(cid: str, ref: str):
    row = tg.resolve(_case(cid), ref[:80])
    if row is None:
        raise HTTPException(404, "that evidence reference does not resolve")
    return row


@app.get("/api/case/{cid}/opinion")
def opinion(cid: str, request: Request):
    c = _case(cid)
    res = tg.investigate(c)
    return {**llm.opinion(c, res["cause"], _visitor(request)), "code_cause_title": res["cause_title"]}


@app.get("/api/case/{cid}/brief")
def case_brief(cid: str, request: Request):
    c = _case(cid)
    res = tg.investigate(c)
    out = llm.narrate(tg.facts(c, res), tg.template(c, res), _visitor(request), llm.SYS_INCIDENT)
    return {"text": out.text, "tier": out.tier, "label": out.label, "grounded": out.grounded}


@app.post("/api/actions/{cid}/propose")
def propose(cid: str):
    try:
        return ac.propose(cid)
    except ac.ActionError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.post("/api/actions/{pid}/decide")
def decide(pid: str, body: Decide):
    try:
        return ac.decide(pid, body.decision, body.by)
    except ac.ActionError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get("/api/audit")
def audit():
    return {"proposals": list(ac.PROPOSALS.values())[-20:], "log": ac.AUDIT[-40:]}


@app.get("/api/eval")
def run_eval():
    return ev.run()
