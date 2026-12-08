from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from . import coexist, config, evaluate, llm, osq, rollout
from . import diagnose as dg
from .data import BY_ID, FLEET

STATIC = Path(__file__).parent / "static"
MAX_BODY = 20_000

app = FastAPI(title="endpoint-fleet-migration-planner", docs_url=None, redoc_url=None)


class PolicyIn(BaseModel):
    name: str = Field(default="draft", max_length=60)
    query: str = Field(max_length=600)
    platforms: list[str] = Field(default_factory=lambda: list(osq.PLATFORMS), max_length=3)
    interval: int = Field(default=3600, ge=1, le=10**7)
    resolution: str = Field(default="Ask IT.", max_length=200)


class DraftIn(BaseModel):
    request: str = Field(max_length=200)
    platform: str = Field(default="macos", pattern="^(windows|macos|linux|all)$")


class WaveIn(BaseModel):
    wave: int = Field(ge=1, le=4)
    apply_fixes: bool = False


@app.middleware("http")
async def _limit_body(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > MAX_BODY:
        return JSONResponse({"error": "request too large"}, status_code=413)
    return await call_next(request)


def _visitor(request: Request) -> str:
    return (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()


def _dev(did: str) -> dict:
    if did not in BY_ID:
        raise HTTPException(404, "unknown device")
    return BY_ID[did]


@app.get("/health")
def health():
    return {"status": "ok", "llm_gateway": bool(os.environ.get("LLM_GATEWAY_URL"))}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/population")
def population():
    return {**dg.population(), "cohorts": dg.cohorts(), "causes": dg.CAUSES, "states": dg.population()["states"]}


@app.get("/api/devices")
def devices(cause: str = "", os_: str = ""):
    rows = []
    for d in FLEET:
        x = dg.diagnose(d)
        if cause and x["cause"] != cause:
            continue
        rows.append({"id": d["id"], "host": d["host"], "os": d["os"], "mdm": d["mdm"], "segment": d["segment"], "cause": x["cause"], "state": x["state"]})
    return rows[:60]


@app.get("/api/device/{did}")
def device(did: str):
    d = _dev(did)
    x = dg.diagnose(d)
    return {"device": {k: v for k, v in d.items() if k != "truth"}, "diagnosis": x,
            "evidence": [{"ref": r, "text": dg.resolve(d, r)} for r in x["evidence"]]}


@app.post("/api/device/{did}/explain")
def explain(did: str, request: Request):
    d = _dev(did)
    x = dg.diagnose(d)
    note = llm.note_for(d, x, _visitor(request))
    return {"note": note.text, "tier": note.tier, "label": note.label, "grounded": note.grounded, "opinion": llm.opinion(d, x, _visitor(request))}


@app.get("/api/config")
def conf():
    return {"committed": [{**p, "yaml": config.to_yaml(p)} for p in config.COMMITTED], "pull_request": config.pull_request(), "drift": config.drift()}


@app.post("/api/lint")
def lint(body: PolicyIn):
    return osq.lint(body.model_dump())


@app.post("/api/dryrun")
def dryrun(body: PolicyIn):
    p = body.model_dump()
    return {"lint": osq.lint(p), "dry_run": osq.dry_run(p)}


@app.post("/api/draft")
def draft(body: DraftIn, request: Request):
    out = llm.draft_policy(body.request, body.platform, _visitor(request))
    plats = list(osq.PLATFORMS) if body.platform == "all" else [body.platform]
    out["dry_run"] = osq.dry_run({"query": out["sql"], "platforms": plats}) if out["lint"]["ok"] else None
    if out["source"] == "model" and out["dry_run"]:
        ref = osq.dry_run({"query": llm.template_sql(body.request, body.platform), "platforms": plats})
        out["reference"] = {"query": llm.template_sql(body.request, body.platform), "pass_pct": ref["pass_pct"]}
        gap = abs((out["dry_run"]["pass_pct"] or 0) - (ref["pass_pct"] or 0))
        out["suspect"] = gap > 20
    if not out["lint"]["ok"] and body.platform == "all":
        key = llm.template_sql(body.request, "macos")
        out["split"] = [{"platform": p, "query": llm.template_sql(body.request, p), "lint": osq.lint({"query": llm.template_sql(body.request, p), "platforms": [p], "interval": 3600, "resolution": "Ask IT."})["ok"]} for p in osq.PLATFORMS] if key else []
    return out


@app.get("/api/rollout")
def rollout_plan():
    ws = rollout.waves()
    return {"gates": rollout.GATES, "waves": [{"wave": i + 1, "name": rollout.NAMES[i], "size": len(w), "cohorts": len({rollout.cohort_key(d) for d in w})}
                                               for i, w in enumerate(ws)], "sequence": rollout.run_all()}


@app.post("/api/rollout/gate")
def gate(body: WaveIn):
    fixed = rollout.known_fixes(body.wave) if body.apply_fixes else set()
    return rollout.evaluate(body.wave, fixed)


@app.get("/api/coexistence")
def coexistence():
    return coexist.matrix()


@app.get("/api/eval")
def eval_():
    return evaluate.report()
