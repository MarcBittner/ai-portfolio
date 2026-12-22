import copy
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, engine, standards

app = FastAPI(title="Ad platform infrastructure cost board")
STATIC = Path(__file__).parent / "static"
USAGE = data.hourly_usage()
BEST = engine.best_commitment(USAGE, standards.STANDARDS["coverage_min_pct"], standards.STANDARDS["coverage_max_pct"])


def fresh():
    return {"items": data.line_items(), "findings": engine.findings()}


STATE = fresh()


class Tag(BaseModel):
    service: str


class Commit(BaseModel):
    hourly_commit: float = Field(ge=0, le=5000)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/costs")
def costs():
    items = STATE["items"]
    return {"months": data.MONTHS, "total": engine.total(items), "trend": [engine.total(items, m) for m in range(len(data.MONTHS))],
            "tagged_pct": engine.tagged_pct(items), "by_team": engine.cost_by(items, "team"),
            "by_service": engine.cost_by(items, "service"), "by_vendor": {
                v: sum(i["monthly"][engine.LAST] for i in items if i["vendor"] == v) for v in {i["vendor"] for i in items}},
            "units": engine.unit_costs(items), "untagged": [i for i in items if not i["tagged"]],
            "services": list(data.SERVICES)}


@app.post("/api/resources/{rid}/tags")
def tag(rid: str, body: Tag):
    if body.service not in data.SERVICES:
        raise HTTPException(422, "unknown service")
    for it in STATE["items"]:
        if it["id"] == rid and not it["tagged"]:
            it.update(service=body.service, team=data.SERVICES[body.service][0], tagged=True)
            return it
    raise HTTPException(404, "no untagged resource with that id")


@app.get("/api/findings")
def get_findings():
    return {"findings": STATE["findings"], "summary": engine.savings_summary(STATE["findings"])}


@app.post("/api/findings/{fid}/advance")
def advance(fid: str):
    f = next((f for f in STATE["findings"] if f["id"] == fid), None)
    if not f:
        raise HTTPException(404, "no such finding")
    try:
        return engine.advance(f, STATE["items"])
    except ValueError as e:
        raise HTTPException(409, str(e)) from e


@app.get("/api/standards")
def get_standards():
    return {"standards": standards.STANDARDS, "plans": standards.PLANS}


@app.post("/api/plans/{name}/check")
def check_plan(name: str):
    try:
        plan = standards.load_plan(name)
    except KeyError as e:
        raise HTTPException(404, "no such plan") from e
    results = standards.check(plan)
    return {"results": results, "failed": sum(not r["ok"] for r in results)}


@app.post("/api/commitment")
def commitment(body: Commit):
    return {"modelled": engine.commitment(USAGE, body.hourly_commit), "recommended": BEST}


@app.get("/api/vendors")
def vendors():
    return [dict(v, used_pct=round(100 * v["used"] / v["commit"]),
                 elapsed_pct=round(100 * (12 - v["months_left"]) / 12)) for v in copy.deepcopy(data.VENDORS)]


@app.get("/api/summary")
def summary():
    failed = sum(not r["ok"] for r in standards.check(standards.load_plan("hand_written")))
    return engine.executive_summary(STATE["items"], STATE["findings"], BEST, failed)


@app.post("/api/reset")
def reset():
    STATE.update(fresh())
    return {"ok": True}
