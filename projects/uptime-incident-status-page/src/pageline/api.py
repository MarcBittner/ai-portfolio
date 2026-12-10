from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from pageline import ai, engine, gateway, guard
from pageline.evaluate import evaluate
from pageline.scenarios import BY_ID, INTERVAL, REGIONS, SCENARIOS, TICKS

app = FastAPI(title="Uptime check to status page")
PAGE = Path(__file__).parent / "static" / "index.html"


class Investigate(BaseModel):
    scenario: str
    use_model: bool = False


class Publish(BaseModel):
    scenario: str
    text: str = Field(max_length=2000)


def find(sid: str):
    if sid not in BY_ID:
        raise HTTPException(404, "unknown scenario")
    return BY_ID[sid]


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"status": "ok", "gateway": gateway.configured()}


@app.get("/api/scenarios")
def scenarios():
    return {
        "regions": REGIONS, "ticks": TICKS, "interval": INTERVAL,
        "scenarios": [{"id": s.id, "title": s.title, "blurb": s.blurb, "feature": s.feature, "script": s.script,
                       "failing_step": s.failing_step, "error": s.error, "failures": s.failures} for s in SCENARIOS],
    }


@app.post("/api/investigate")
def investigate(body: Investigate, request: Request):
    sc = find(body.scenario)
    inc = engine.confirm(sc.failures)
    out = {"incident": inc, "paging": engine.paging(inc), "evidence": [asdict(e) for e in sc.evidence],
           "cause": None, "drafts": None}
    if inc["declared"]:
        rc = engine.root_cause(sc)
        visitor = request.headers.get("x-forwarded-for", "local").split(",")[0].strip()
        out.update(cause=rc, drafts=ai.draft(sc, inc, rc, visitor, body.use_model))
    return out


@app.post("/api/publish")
def publish(body: Publish):
    sc = find(body.scenario)
    inc = engine.confirm(sc.failures)
    if not inc["declared"]:
        return {"published": False, "problems": ["There is no incident to post about."]}
    problems = guard.check_update(sc, body.text, still_failing=True)
    return {"published": not problems, "problems": problems, "status": inc["status"]}


@app.get("/api/eval")
def eval_report():
    return evaluate()
